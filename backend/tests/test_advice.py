from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.timeutil import today_ist, utc_now
from app.models import CardRecommendation, CardRuleVersion, RuleVersionVerification, SpendProfile, User
from tests.conftest import PASSWORD, sign_up
from tests.test_purchases import API, AURORA, BOREAL, COBALT, UNVERIFIED, add_cards, ok
from tests.test_transactions import record

TODAY = today_ist().isoformat()
INSIGHTS, ADVISOR = f"{API}/portfolio/insights", f"{API}/advisor"


def declare(client: TestClient, **amounts: str) -> dict:
    return ok(client.put(f"{API}/portfolio/spend-profile", json={"amounts": amounts}))


def analyse(client: TestClient) -> dict:
    return ok(client.post(f"{ADVISOR}/analyze"))


def detail(client: TestClient, insight: dict) -> dict:
    return ok(client.get(f"{ADVISOR}/recommendations/{insight['id']}"))


def judge(client: TestClient, insight: dict, status: str, **extra):
    return client.post(f"{ADVISOR}/recommendations/{insight['id']}/feedback", json={"status": status} | extra)


# --- Spending ---------------------------------------------------------------------------------------


def test_spend_profile_is_replaced_as_a_whole(user_client: TestClient, db: Session):
    saved = declare(user_client, DINING="6000", FLIGHTS="4000.50", RENT="0")
    amounts = {c["category"]: c["monthly_amount"] for c in saved["categories"] if c["monthly_amount"]}
    assert amounts == {"DINING": "6000.00", "FLIGHTS": "4000.50"} and saved["total"] == "10000.50"
    assert len(saved["categories"]) == 23
    assert declare(user_client, DINING="6000")["total"] == "6000.00"
    assert db.scalar(select(func.count()).select_from(SpendProfile)) == 1


@pytest.mark.parametrize(
    "amounts", [{"NOPE": "5"}, {"DINING": "-1"}, {"DINING": "10000001"}, {"DINING": "x"}]
)
def test_wrong_profiles_are_refused(user_client: TestClient, amounts):
    response = user_client.put(f"{API}/portfolio/spend-profile", json={"amounts": amounts})
    assert response.status_code == 422 and next(iter(amounts)) in str(response.json()["errors"])


def test_spending_groups_count_nothing_twice(user_client: TestClient):
    cards = add_cards(user_client, AURORA)
    record(user_client, cards[AURORA], "3200", transaction_date=TODAY)
    refunded = record(user_client, cards[AURORA], "900", transaction_date=TODAY, category="DINING")
    path = f"{API}/transactions/{refunded['id']}/adjustments"
    ok(user_client.post(path, json={"amount": "900", "adjustment_date": TODAY}), 201)
    # ₹3,200 of this month's ₹5,000 is recorded, so only ₹1,800 is added for it.
    declare(user_client, FASHION="5000")
    data = ok(user_client.get(f"{API}/portfolio/spending-analysis?months=3"))
    groups = {g["group"]: g for g in data["groups"]}
    assert list(groups) == [
        "ONLINE_SHOPPING", "OFFLINE_SHOPPING", "DINING", "TRAVEL", "ENTERTAINMENT", "OTHER",
    ]  # fmt: skip
    online = groups["ONLINE_SHOPPING"]
    assert (online["recorded_amount"], online["declared_amount"]) == ("3200.00", "11800.00")
    assert data["total"] == "15000.00" and online["share"] == "100"
    assert groups["DINING"]["amount"] == "0.00" and data["basis"]["recorded_purchases"] == 1


# --- Insights ---------------------------------------------------------------------------------------


def test_no_conclusions_without_data(user_client: TestClient):
    cards = add_cards(user_client, AURORA, BOREAL)
    record(user_client, cards[AURORA], transaction_date=TODAY)
    data = ok(user_client.get(INSIGHTS))
    assert data["basis"]["sufficiency"] == "NONE" and data["cards_held"] == 2
    assert not data["categories"] and data["missed"] is None
    assert "not your complete spending" in data["basis"]["notice"]
    assert user_client.get(f"{INSIGHTS}?months=5").status_code == 422
    assert user_client.get(f"{INSIGHTS}?months=x").status_code == 422


def test_insights_describe_the_held_cards(user_client: TestClient):
    cards = add_cards(user_client, AURORA, BOREAL, COBALT, UNVERIFIED)
    for _ in range(4):
        record(user_client, cards[AURORA], "2000", transaction_date=TODAY, merchant_slug="freshbasket",
               category="GROCERIES")  # fmt: skip
    record(user_client, cards[BOREAL], "3200", transaction_date=TODAY)
    data = ok(user_client.get(f"{INSIGHTS}?months=3"))
    assert data["basis"]["sufficiency"] == "LOW" and data["basis"]["recorded_amount"] == "11200.00"
    assert [c["slug"] for c in data["cards_without_rules"]] == [UNVERIFIED]
    usage = {u["card"]["slug"]: (u["purchases"], u["amount"], u["share"]) for u in data["usage"]}
    assert usage == {AURORA: (4, "8000.00", "71.43"), BOREAL: (1, "3200.00", "28.57")}
    assert [c["category"] for c in data["categories"]] == ["GROCERIES", "FASHION"]
    for category in data["categories"]:
        values = [Decimal(r["value"]) for r in category["returns"]]
        assert values == sorted(values, reverse=True) and len(values) == 3
        assert category["on_best_card"] <= category["recorded_purchases"]
    missed = data["missed"]
    assert missed["compared"] == 5 and missed["count"] >= len(missed["items"]) > 0
    for item in missed["items"]:
        assert Decimal(item["extra"]) == Decimal(item["better_value"]) - Decimal(item["value"]) >= 10
        assert item["better_card"]["slug"] != item["card"]["slug"]


def test_removed_cards_still_count_as_used(user_client: TestClient):
    cards = add_cards(user_client, AURORA, BOREAL)
    for _ in range(5):
        record(user_client, cards[BOREAL], transaction_date=TODAY)
    assert user_client.delete(f"{API}/cards/{cards[BOREAL]}").status_code == 204
    data = ok(user_client.get(INSIGHTS))
    assert data["cards_held"] == 1 and data["usage"][0]["card"]["slug"] == BOREAL
    assert data["categories"][0]["on_best_card"] == 0


# --- Advisor ----------------------------------------------------------------------------------------


def test_advisor_explains_what_is_missing(user_client: TestClient):
    assert analyse(user_client)["needs"] == "CARDS"
    cards = add_cards(user_client, BOREAL)
    assert analyse(user_client)["needs"] == "SPENDING"
    unverified = add_cards(user_client, UNVERIFIED)[UNVERIFIED]
    declare(user_client, DINING="20000", FASHION="30000")
    blocked = analyse(user_client)
    assert blocked["insight"] is None and "no verified terms" in blocked["message"]
    assert user_client.delete(f"{API}/cards/{unverified}").status_code == 204
    assert analyse(user_client)["insight"] and cards


def test_unverified_card_does_not_block_the_answer_no(user_client: TestClient):
    add_cards(user_client, BOREAL, UNVERIFIED)
    declare(user_client, GROCERIES="500")
    insight = analyse(user_client)["insight"]
    assert insight["kind"] == "NO_CHANGE" and "left out" in detail(user_client, insight)["basis_notice"]


def test_small_spending_needs_no_new_card(user_client: TestClient):
    add_cards(user_client, AURORA, COBALT)
    declare(user_client, GROCERIES="500")
    insight = analyse(user_client)["insight"]
    assert (insight["kind"], insight["title"]) == ("NO_CHANGE", "You already have sufficient cards")
    assert insight["text"] == "Another credit card may not provide meaningful additional benefits."
    full = detail(user_client, insight)
    assert Decimal(full["net_benefit"]) < Decimal(full["threshold"]) == 1500
    assert "came closest" in full["reason"]


def suggestion(client: TestClient) -> dict:
    add_cards(client, BOREAL)
    declare(client, FASHION="20000", ELECTRONICS="25000", FLIGHTS="15000", DINING="15000")
    insight = analyse(client)["insight"]
    assert insight["kind"] == "ADD_CARD", detail(client, insight)
    return insight


def test_suggestion_adds_up(user_client: TestClient):
    full = detail(user_client, suggestion(user_client))
    value = {
        k: Decimal(full[k]) for k in ("earned", "given_up", "elsewhere", "gain", "net_benefit", "threshold")
    }
    assert value["earned"] - value["given_up"] + value["elsewhere"] == value["gain"]
    assert value["gain"] - Decimal(full["fees"]["total"]) == value["net_benefit"] >= value["threshold"]
    assert full["yearly_spend"] == "900000.00" and value["threshold"] == 4500
    assert full["categories"][0]["current_card"]["slug"] == BOREAL
    assert full["conditions"] and full["links"]["product_url"].startswith("https://")
    assert full["is_held"] is False and full["confidence"] == "MEDIUM"
    nets = [value["net_benefit"], *(Decimal(c["net"]) for c in full["other_cards"])]
    assert nets == sorted(nets, reverse=True)
    add_cards(user_client, full["card"]["slug"])
    assert detail(user_client, full)["is_held"] is True


def test_analysis_repeats_weekly_or_after_a_change(user_client: TestClient, db: Session):
    first = suggestion(user_client)
    again = analyse(user_client)
    assert again["insight"] is None and "Nothing changed" in again["message"]
    ok(judge(user_client, first, "SAVED"))
    db.execute(update(CardRecommendation).values(created_at=utc_now() - timedelta(days=8)))
    second = analyse(user_client)["insight"]
    assert second["card"] == first["card"] and second["status"] == "SAVED"
    declare(user_client, GROCERIES="500")
    third = analyse(user_client)["insight"]
    assert third["kind"] == "NO_CHANGE"
    items = ok(user_client.get(f"{ADVISOR}/recommendations"))["items"]
    assert [(i["id"], i["status"]) for i in items] == [
        (third["id"], "NEW"), (second["id"], "OUTDATED"), (first["id"], "OUTDATED"),
    ]  # fmt: skip
    assert judge(user_client, first, "DISMISSED").status_code == 409


def test_dismissed_card_stays_away_for_90_days(user_client: TestClient, db: Session):
    first = suggestion(user_client)
    refused = judge(user_client, first, "DISMISSED", reason="4111 1111 1111 1111")
    assert refused.status_code == 422
    done = ok(judge(user_client, first, "DISMISSED", reason="Fee is too high"))
    assert done["hidden_until"] == (today_ist() + timedelta(days=90)).isoformat()
    inbox = ok(user_client.get(f"{ADVISOR}/recommendations"))
    assert inbox["items"] == [] and inbox["dismissed"] == 1
    hidden = ok(user_client.get(f"{ADVISOR}/recommendations?dismissed=true"))["items"]
    assert [i["id"] for i in hidden] == [first["id"]]
    # Dismissing alone is no reason for a new analysis.
    assert analyse(user_client)["insight"] is None
    declare(user_client, FASHION="21000", ELECTRONICS="25000", FLIGHTS="15000", DINING="15000")
    second = analyse(user_client)["insight"]
    assert second["card"]["slug"] != first["card"]["slug"]
    if second["kind"] == "ADD_CARD":
        assert judge(user_client, first, "SAVED").status_code == 409
    db.execute(update(CardRecommendation).values(hidden_until=today_ist()))
    declare(user_client, FASHION="22000", ELECTRONICS="25000", FLIGHTS="15000", DINING="15000")
    assert analyse(user_client)["insight"]["card"] == first["card"]


def test_cards_with_old_terms_are_not_suggested(user_client: TestClient, db: Session):
    db.execute(update(RuleVersionVerification).values(verified_at=utc_now() - timedelta(days=120)))
    old = utc_now() - timedelta(days=120)
    db.connection().exec_driver_sql("ALTER TABLE card_rule_versions DISABLE TRIGGER USER")
    db.execute(update(CardRuleVersion).values(published_at=old))
    db.connection().exec_driver_sql("ALTER TABLE card_rule_versions ENABLE TRIGGER USER")
    db.expire_all()
    add_cards(user_client, BOREAL)
    declare(user_client, FASHION="50000")
    insight = analyse(user_client)["insight"]
    assert insight["title"] == "No other card to compare" and insight["card"] is None
    assert detail(user_client, insight)["links"] is None


def test_the_database_allows_one_open_suggestion(user_client: TestClient, db: Session):
    row = db.get(CardRecommendation, suggestion(user_client)["id"])
    values = {c.name: getattr(row, c.name) for c in CardRecommendation.__table__.columns if c.name != "id"}
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(CardRecommendation(**values))
        db.flush()


def test_other_people_cannot_read_an_insight(user_client: TestClient, new_client, db: Session):
    insight = suggestion(user_client)
    other = sign_up(new_client(), "other@example.com")
    assert other.get(f"{ADVISOR}/recommendations/{insight['id']}").status_code == 404
    assert judge(other, insight, "DISMISSED").status_code == 404
    assert new_client().get(INSIGHTS).status_code == 401
    ok(user_client.post(f"{API}/users/me/deletion", json={"password": PASSWORD}))
    assert db.scalar(select(func.count(CardRecommendation.id))) == 0
    assert db.scalar(select(func.count(User.id))) == 1
