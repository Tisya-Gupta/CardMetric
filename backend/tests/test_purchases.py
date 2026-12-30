from collections.abc import Callable
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.timeutil import today_ist
from app.models import CalculationTrace, MerchantOffer, PurchaseScenario, RewardValuationRecord
from app.services import narration
from tests.conftest import sign_up

API = "/api/v1"
AURORA, BOREAL, COBALT = "aurora-voyager-gold-visa", "boreal-clickmax-visa", "cobalt-shopback-mastercard"
UNVERIFIED = "hdfc-regalia-gold-visa"


def ok(response, status: int = 200):
    assert response.status_code == status, response.text
    return response.json()


def add_cards(client: TestClient, *slugs: str) -> dict[str, str]:
    return {slug: ok(client.post(f"{API}/cards", json={"card_slug": slug}), 201)["id"] for slug in slugs}


def phone(**changes) -> dict:
    return {
        "product": "Phone", "merchant_slug": "shopkart", "category": "SMARTPHONES", "amount": "80000",
        "purchase_date": today_ist().isoformat(), "channel": "ONLINE",
    } | changes  # fmt: skip


def by_card(scenario: dict) -> dict[str, dict]:
    """The best result of each card by effective cost."""
    options = {o["id"]: o for o in scenario["options"]}
    ranked = [options[i] for i in scenario["rankings"]["lowest_effective_cost"]["option_ids"]]
    return {o["card"]["slug"]: o for o in ranked}


@pytest.fixture
def shopper(user_client: TestClient) -> TestClient:
    add_cards(user_client, AURORA, BOREAL, COBALT)
    return user_client


def test_compares_cards_with_offers(shopper: TestClient):
    scenario = ok(shopper.post(f"{API}/purchases/compare", json=phone()), 201)
    cards = by_card(scenario)
    assert list(cards) == [AURORA, BOREAL, COBALT]
    aurora = cards[AURORA]
    assert (aurora["amount_payable"], aurora["points"]) == ("75000.00", "1875")
    assert (aurora["reward_value"], aurora["effective_cost"]) == ("612.44", "74387.56")
    assert aurora["offers"] == ["₹5,000 off smartphones with Aurora cards"]
    assert (cards[BOREAL]["posted_offers"], cards[BOREAL]["effective_cost"]) == ("1500.00", "77500.00")
    assert (cards[COBALT]["store_balance"], cards[COBALT]["effective_cost_low"]) == ("2400.00", "76000.00")
    assert scenario["verified_offers_found"] == 2

    rewards = scenario["rankings"]["highest_reward"]["option_ids"]
    options = {o["id"]: o for o in scenario["options"]}
    assert options[rewards[0]]["card"]["slug"] == BOREAL


def test_question_changes_the_answer_and_keeps_the_original(shopper: TestClient):
    scenario = ok(shopper.post(f"{API}/purchases/compare", json=phone()), 201)
    question = next(q for q in scenario["questions"] if q["key"].startswith("OFFER_USED"))
    assert question["winner_becomes"] == "ClickMax"
    path = f"{API}/purchases/{scenario['id']}"
    answered = ok(shopper.post(f"{path}/answers", json={"answers": {question["key"]: True}}), 201)
    assert answered["id"] != scenario["id"] and next(iter(by_card(answered))) == BOREAL

    original = ok(shopper.get(path))
    assert original["is_latest"] is False and original["options"] == scenario["options"]
    history = ok(shopper.get(f"{API}/purchases/history"))["items"]
    assert [item["id"] for item in history] == [answered["id"]]
    assert history[0]["best_card"] == "ClickMax"

    refused = shopper.post(f"{path}/answers", json={"answers": {"FACT:SOMETHING_ELSE": True}})
    assert refused.status_code == 422


def test_membership_answer_is_remembered(shopper: TestClient):
    first = ok(shopper.post(f"{API}/purchases/compare", json=phone(amount="9999")), 201)
    assert by_card(first)[COBALT]["store_balance"] == "299.00"
    key = "FACT:SHOPKART_PLUS_MEMBER"
    path = f"{API}/purchases/{first['id']}/answers"
    second = ok(shopper.post(path, json={"answers": {key: True}}), 201)
    assert by_card(second)[COBALT]["store_balance"] == "499.00"
    assert ok(shopper.get(f"{API}/users/me"))["facts"] == {"SHOPKART_PLUS_MEMBER": True}
    third = ok(shopper.post(f"{API}/purchases/compare", json=phone(amount="9999")), 201)
    assert by_card(third)[COBALT]["store_balance"] == "499.00"
    assert all(a["key"] != key for a in by_card(third)[COBALT]["assumptions"])


def test_explanation_reads_the_stored_calculation(shopper: TestClient, db: Session):
    scenario = ok(shopper.post(f"{API}/purchases/compare", json=phone()), 201)
    aurora = by_card(scenario)[AURORA]
    path = f"{API}/purchases/{scenario['id']}/options/{aurora['id']}/explanation"
    before = ok(shopper.get(path))
    assert before["summary"][0] == "With Voyager Gold you pay ₹75,000 after ₹5,000 off."
    kinds = [step["kind"] for step in before["steps"]]
    assert kinds[0] == "PRICE" and kinds[-1] == "EFFECTIVE" and "DISCOUNT" in kinds
    discount = next(s for s in before["steps"] if s["kind"] == "DISCOUNT")
    assert discount["source"]["quote"].startswith("Flat ₹5,000")
    chosen = next(v for v in before["point_values"] if v["is_chosen"])
    assert (chosen["key"], chosen["value"]) == ("vouchers", "612.44")
    assert before["can_reword"] is False and before["rules_version"] == 2

    offer = db.scalar(select(MerchantOffer).where(MerchantOffer.title.startswith("₹5,000 off")))
    offer.status = "WITHDRAWN"
    db.commit()
    assert ok(shopper.get(path)) == before
    again = ok(shopper.post(f"{API}/purchases/compare", json=phone()), 201)
    assert by_card(again)[AURORA]["amount_payable"] == "80000.00"


def test_rules_of_the_purchase_date_apply(user_client: TestClient):
    add_cards(user_client, AURORA)
    old_day = "2026-06-30"
    body = phone(amount="3000", merchant_slug="freshbasket", category="GROCERIES")
    before = ok(user_client.post(f"{API}/purchases/compare", json=body | {"purchase_date": old_day}), 201)
    after = ok(user_client.post(f"{API}/purchases/compare", json=body | {"purchase_date": "2026-07-01"}), 201)
    assert (before["options"][0]["points"], after["options"][0]["points"]) == ("80", "75")


def test_unverified_card_is_listed_without_numbers(user_client: TestClient):
    add_cards(user_client, UNVERIFIED, BOREAL)
    body = phone(merchant_slug=None, merchant_name="Corner Mobile Shop", channel="OFFLINE", amount="5000")
    scenario = ok(user_client.post(f"{API}/purchases/compare", json=body), 201)
    assert [c["card"]["slug"] for c in scenario["not_compared"]] == [UNVERIFIED]
    assert "verified" in scenario["not_compared"][0]["reason"]
    assert scenario["merchant_slug"] is None and scenario["verified_offers_found"] == 0
    assert [o["points"] for o in scenario["options"]] == ["50"]


def test_typed_shop_name_is_recognised(shopper: TestClient):
    body = phone(merchant_slug=None, merchant_name="  shopkart (DEMO) ")
    assert ok(shopper.post(f"{API}/purchases/compare", json=body), 201)["merchant_name"] == "ShopKart (demo)"


def test_emi_limits_and_checkout_offer(shopper: TestClient):
    cards = {c["card"]["slug"]: c["id"] for c in ok(shopper.get(f"{API}/cards"))}
    emi = phone(payment_mode="NO_COST_EMI", emi_months=6, card_ids=[cards[AURORA]])
    result = ok(shopper.post(f"{API}/purchases/compare", json=emi), 201)["options"][0]
    assert result["points"] == "0" and float(result["emi_extra"]) > 234

    limits = ok(shopper.get(f"{API}/purchases/limits"))
    online = next(x for x in limits if x["cap_key"] == "online_5x_month")
    assert (online["limit"], online["used"], online["unit"]) == ("10000", "0", "POINTS")
    body = phone(
        card_ids=[cards[BOREAL]],
        cap_usage=[{"card_id": cards[BOREAL], "cap_key": "online_5x_month", "used": "9900"}],
        checkout_offer={"kind": "INSTANT_DISCOUNT", "amount": "2000", "card_id": cards[BOREAL]},
    )
    scenario = ok(shopper.post(f"{API}/purchases/compare", json=body), 201)
    own = next(o for o in scenario["options"] if o["offers"] == ["Offer you saw at checkout"])
    assert (own["amount_payable"], own["points"]) == ("78000.00", "880")
    assert any("not verified" in a["text"] for a in own["assumptions"])
    assert not any((a["key"] or "").startswith("CAP_REACHED") for a in own["assumptions"])


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"amount": "0"}, "amount"),
        ({"amount": "12.345"}, "amount"),
        ({"purchase_date": "2020-01-01"}, "purchase_date"),
        ({"category": "NOPE"}, "category"),
        ({"merchant_slug": "nope"}, "merchant_slug"),
        ({"product": "Paid with 4111 1111 1111 1111"}, "product"),
        ({"checkout_offer": {"kind": "INSTANT_DISCOUNT", "amount": "90000"}}, "checkout_offer.amount"),
    ],
)
def test_bad_input_names_the_field(shopper: TestClient, change: dict, field: str):
    response = shopper.post(f"{API}/purchases/compare", json=phone(**change))
    assert response.status_code == 422
    assert field in {e["field"] for e in response.json()["errors"]}


def test_needs_a_card_and_an_owner(shopper: TestClient, new_client: Callable[[], TestClient]):
    scenario = ok(shopper.post(f"{API}/purchases/compare", json=phone()), 201)
    path = f"{API}/purchases/{scenario['id']}"
    option = scenario["options"][0]["id"]
    assert new_client().get(path).status_code == 401
    other = sign_up(new_client(), "arjun@example.com")
    assert other.post(f"{API}/purchases/compare", json=phone()).json()["code"] == "NO_CARDS"
    assert other.get(path).status_code == 404
    assert other.get(f"{path}/options/{option}/explanation").status_code == 404
    assert other.post(f"{path}/answers", json={"answers": {"FACT:ABC": True}}).status_code == 404
    assert ok(other.get(f"{API}/purchases/history"))["items"] == []
    stolen = [c["id"] for c in ok(shopper.get(f"{API}/cards"))][:1]
    add_cards(other, BOREAL)
    assert other.post(f"{API}/purchases/compare", json=phone(card_ids=stolen)).status_code == 404


def test_history_pages_and_dashboard(shopper: TestClient):
    for amount in ("1000", "2000", "3000", "4000"):
        ok(shopper.post(f"{API}/purchases/compare", json=phone(amount=amount)), 201)
    page = ok(shopper.get(f"{API}/purchases/history", params={"limit": 3}))
    assert [i["amount"] for i in page["items"]] == ["4000.00", "3000.00", "2000.00"]
    rest = ok(shopper.get(f"{API}/purchases/history", params={"limit": 3, "before": page["next_before"]}))
    assert [i["amount"] for i in rest["items"]] == ["1000.00"] and rest["next_before"] is None
    dashboard = ok(shopper.get(f"{API}/dashboard"))
    assert dashboard["cards_held"] == 3 and len(dashboard["recent_comparisons"]) == 3


def test_stored_calculations_cannot_change(shopper: TestClient, db: Session):
    ok(shopper.post(f"{API}/purchases/compare", json=phone()), 201)
    with pytest.raises(DBAPIError), db.begin_nested():
        db.execute(update(CalculationTrace).values(trace_hash="0" * 64))


def test_removing_an_account_removes_comparisons(shopper: TestClient, db: Session):
    ok(shopper.post(f"{API}/purchases/compare", json=phone()), 201)
    ok(shopper.post(f"{API}/users/me/deletion", json={"password": "correct-horse-42"}))
    db.expire_all()
    assert db.scalar(select(PurchaseScenario.id)) is None
    assert db.scalar(text("SELECT count(*) FROM calculation_traces")) == 0


# --- Point values -----------------------------------------------------------------------------------


def test_valuation_by_profile(user_client: TestClient, db: Session):
    def value(**extra):
        body = {"card_slug": AURORA, "points": "3625", **extra}
        return ok(user_client.post(f"{API}/rewards/valuate", json=body))

    assert (value()["value"], value()["valued_as"]) == ("1184.06", "Vouchers")
    assert value(valuation_profile="CONSERVATIVE")["value"] == "459.06"
    assert value(valuation_profile="TRAVEL")["value"] == "1727.81"
    custom = value(valuation_profile="CUSTOM", custom_inr_per_point="5")
    assert custom["per_point"] == "0.65" and custom["notes"]
    assert len(custom["options"]) == 4
    assert len(db.scalars(select(RewardValuationRecord)).all()) == 5

    def code(slug: str) -> str:
        body = {"card_slug": slug, "points": "100"}
        return user_client.post(f"{API}/rewards/valuate", json=body).json()["code"]

    assert (code(COBALT), code(UNVERIFIED), code("nope")) == ("NO_POINTS", "NO_VERIFIED_RULES", "NOT_FOUND")


def test_rules_and_redemption_options_of_a_held_card(user_client: TestClient):
    cards = add_cards(user_client, AURORA, UNVERIFIED)
    assert len(ok(user_client.get(f"{API}/cards/{cards[AURORA]}/redemption-options"))) == 4
    assert ok(user_client.get(f"{API}/cards/{cards[AURORA]}/rules"))["earning"]
    assert user_client.get(f"{API}/cards/{cards[UNVERIFIED]}/rules").status_code == 404


# --- Optional rewording -----------------------------------------------------------------------------


class FakeModel:
    name = "test"

    def __init__(self, answer: str) -> None:
        self.answer = answer

    def complete_json(self, system: str, user: str):
        assert "ShopKart" not in user and "riya" not in user.lower()
        return {"text": self.answer}


def test_rewording_needs_consent_and_true_numbers(shopper: TestClient, monkeypatch: pytest.MonkeyPatch):
    scenario = ok(shopper.post(f"{API}/purchases/compare", json=phone()), 201)
    aurora = by_card(scenario)[AURORA]
    path = f"{API}/purchases/{scenario['id']}/options/{aurora['id']}/reword"
    model = FakeModel("You save ₹9,999 for sure.")
    monkeypatch.setattr(narration, "get_language_model", lambda: model)
    assert shopper.post(path).json()["code"] == "CONSENT_REQUIRED"
    ok(shopper.put(f"{API}/users/me/consents", json={"AI_NARRATION": True}))
    assert shopper.post(path).status_code == 503
    model.answer = "You pay ₹75,000 and the real cost is about ₹74,387.56."
    assert ok(shopper.post(path))["reworded_summary"] == model.answer


# --- Offers administration --------------------------------------------------------------------------


def test_offer_needs_source_and_second_person(admin_client: Callable[..., TestClient], shopper: TestClient):
    editor, reviewer = admin_client("EDITOR"), admin_client("REVIEWER")
    base = f"{API}/admin/offers"
    today = today_ist()
    body = {
        "merchant_slug": "shopkart", "title": "₹700 off for everyone", "offer_type": "INSTANT_DISCOUNT",
        "value_type": "FLAT", "value": "700", "first_day": today.isoformat(),
        "last_day": (today + timedelta(days=5)).isoformat(),
        "conditions": [{"type": "NETWORK_IN", "networks": ["MASTERCARD"]}],
    }  # fmt: skip
    assert editor.post(base, json=body | {"last_day": "2020-01-01"}).status_code == 422
    lists = [{"type": "MERCHANT_IN_SET", "set_key": "store"}]
    assert editor.post(base, json=body | {"conditions": lists}).status_code == 422
    assert reviewer.post(base, json=body).status_code == 403
    offer = ok(editor.post(base, json=body), 201)
    path = f"{base}/{offer['id']}"
    assert editor.post(f"{path}/submit").status_code == 422

    source = {
        "title": "Offer page",
        "url": "https://bank.example/o",
        "text": "Flat ₹700 off with Mastercard.",
    }
    document = ok(editor.post(f"{API}/admin/sources/text", json=source), 201)["id"]
    quote = {"page": 1, "quote": "Flat ₹700 off with Mastercard"}
    citation = ok(editor.post(f"{API}/admin/sources/{document}/citations", json=quote), 201)["id"]
    ok(editor.put(path, json=body | {"citation_id": citation}))
    ok(editor.post(f"{path}/submit"))
    assert editor.post(f"{path}/publish").status_code == 403
    assert ok(reviewer.post(f"{path}/reject", json={"reason": "Check the date"}))["status"] == "DRAFT"
    ok(editor.post(f"{path}/submit"))
    published = ok(reviewer.post(f"{path}/publish"))
    assert published["condition_texts"] == ["on Mastercard"]
    assert editor.put(path, json=body).status_code == 409
    assert editor.delete(path).status_code == 409

    scenario = ok(shopper.post(f"{API}/purchases/compare", json=phone(amount="2000")), 201)
    assert by_card(scenario)[COBALT]["amount_payable"] == "1300.00"

    other = next(
        o for o in ok(editor.get(base)) if o["merchant_slug"] == "shopkart" and o["id"] != offer["id"]
    )
    pair = {"other_offer_id": other["id"], "combine": True}
    assert editor.put(f"{path}/compatibility", json=pair).status_code == 403
    assert ok(reviewer.put(f"{path}/compatibility", json=pair))["combines_with"][0]["id"] == other["id"]
    pair["combine"] = False
    assert ok(reviewer.put(f"{path}/compatibility", json=pair))["combines_with"] == []

    assert ok(reviewer.post(f"{path}/withdraw", json={"reason": "Ended early"}))["status"] == "WITHDRAWN"
    scenario = ok(shopper.post(f"{API}/purchases/compare", json=phone(amount="2000")), 201)
    assert by_card(scenario)[COBALT]["amount_payable"] == "2000.00"


def test_database_refuses_edits_to_published_offers(db: Session):
    with pytest.raises(DBAPIError), db.begin_nested():
        db.execute(update(MerchantOffer).where(MerchantOffer.status == "PUBLISHED").values(value=99999))
    with pytest.raises(DBAPIError), db.begin_nested():
        db.execute(text("DELETE FROM merchant_offers"))
