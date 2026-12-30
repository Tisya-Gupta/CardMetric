from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.timeutil import today_ist
from app.models import CalculationTrace, Transaction, User
from app.services import daily
from app.services.engine_inputs import period_bounds
from tests.conftest import PASSWORD, sign_up
from tests.test_purchases import API, AURORA, BOREAL, COBALT, UNVERIFIED, add_cards, by_card, ok, phone

# A day far enough back that every reward should have arrived, under the current Aurora terms.
DAY = today_ist() - timedelta(days=80)
LATE_CREDIT = (DAY + timedelta(days=20)).isoformat()
CAP = "CAP_REACHED:partner_bonus_month"


@pytest.fixture
def cards(user_client: TestClient) -> dict[str, str]:
    return add_cards(user_client, AURORA, BOREAL, COBALT)


def bought(card_id: str, amount: str = "3200", **changes) -> dict:
    return {
        "client_key": str(uuid4()), "user_card_id": card_id, "merchant_slug": "stylestreet", "category": "FASHION",
        "transaction_date": DAY.isoformat(), "amount_charged": amount,
    } | changes  # fmt: skip


def record(client: TestClient, card_id: str, amount: str = "3200", **changes) -> dict:
    return ok(client.post(f"{API}/transactions", json=bought(card_id, amount, **changes)), 201)


def receive(client: TestClient, purchase: dict, quantity: str, **changes) -> dict:
    body = {"quantity": quantity, "unit": "POINTS", "credited_on": LATE_CREDIT, "unchanged": True} | changes
    return ok(client.post(f"{API}/transactions/{purchase['id']}/actual-rewards", json=body), 201)


def answer(client: TestClient, purchase: dict, key: str, reply: str) -> dict:
    path = f"{API}/reconciliations/{purchase['report']['id']}/answers"
    return ok(client.post(path, json={"answers": {key: reply}}), 201)


def test_recording_saves_the_expectation_once(user_client: TestClient, cards, db: Session):
    body = bought(cards[AURORA])
    first = ok(user_client.post(f"{API}/transactions", json=body), 201)
    again = ok(user_client.post(f"{API}/transactions", json=body), 201)
    assert first["id"] == again["id"] and db.scalar(select(func.count(Transaction.id))) == 1
    prediction = first["prediction"]
    assert (prediction["expected"], prediction["worst"], prediction["best"]) == ("400", "80", "400")
    assert [(c["title"], c["expected"]) for c in prediction["components"]] == [
        ("Base reward points on retail spends", "80"), ("Bonus points at partner shops", "320"),
    ]  # fmt: skip
    assert first["group"] == "OVERDUE" and first["report"]["is_overdue"] is True
    assert prediction["steps"][0]["kind"] == "PRICE" and prediction["rules_version"] == 2


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"transaction_date": (today_ist() + timedelta(days=1)).isoformat()}, "transaction_date"),
        ({"transaction_date": "2001-01-01"}, "transaction_date"),
        ({"original_price": "3000"}, "original_price"),
        ({"category": "NOPE"}, "category"),
        ({"merchant_slug": "nope"}, "merchant_slug"),
        ({"offer_ids": [str(uuid4())]}, "offer_ids"),
        ({"note": "card 4111 1111 1111 1111"}, "note"),
        ({"amount_charged": "0"}, "amount_charged"),
        ({"reported_mcc": "56"}, "reported_mcc"),
    ],
)
def test_wrong_details_are_refused(user_client: TestClient, cards, changes, field):
    response = user_client.post(f"{API}/transactions", json=bought(cards[AURORA], **changes))
    assert response.status_code == 422 and field in str(response.json()["errors"])


def test_partly_used_limit_question(user_client: TestClient, cards):
    purchase = receive(user_client, record(user_client, cards[AURORA]), "250")
    report = purchase["report"]
    assert (report["status"], report["difference"]) == ("INSUFFICIENT_INFORMATION", "-150")
    assert report["questions"][0]["key"] == CAP and purchase["group"] == "NEEDS_ANSWER"

    unsure = answer(user_client, purchase, CAP, "NOT_SURE")
    assert unsure["report"]["questions"][0]["reply"] == "NOT_SURE"
    stale = user_client.post(f"{API}/reconciliations/{report['id']}/answers", json={"answers": {CAP: "YES"}})
    assert stale.status_code == 409
    no = answer(user_client, unsure, CAP, "NO")
    assert (no["report"]["status"], no["group"]) == ("NEEDS_INVESTIGATION", "ASK_BANK")
    assert "I expected 400 reward points, but 250 were credited" in no["report"]["bank_message"]
    assert len(no["report_history"]) == 3
    old = ok(user_client.get(f"{API}/reconciliations/{report['id']}"))
    assert old["status"] == "INSUFFICIENT_INFORMATION"


def test_yes_explains_the_difference(user_client: TestClient, cards):
    purchase = receive(user_client, record(user_client, cards[AURORA]), "250")
    yes = answer(user_client, purchase, CAP, "YES")
    assert (yes["report"]["status"], yes["report"]["confidence"]) == ("EXPLAINED_DIFFERENCE", "CONFIRMED")
    refused = user_client.post(
        f"{API}/reconciliations/{yes['report']['id']}/answers", json={"answers": {CAP: "YES"}}
    )
    assert refused.status_code == 422


def test_entries_add_up_and_duplicates_need_confirmation(user_client: TestClient, cards):
    purchase = receive(user_client, record(user_client, cards[AURORA]), "80")
    assert purchase["report"]["causes"] == ["BASE_ONLY"]
    path = f"{API}/transactions/{purchase['id']}/actual-rewards"
    body = {"quantity": "80", "unit": "POINTS", "credited_on": LATE_CREDIT}
    duplicate = user_client.post(path, json=body)
    assert (duplicate.status_code, duplicate.json()["code"]) == (409, "DUPLICATE_REWARD")
    matched = receive(user_client, purchase, "320")
    assert (matched["report"]["status"], matched["actual"]) == ("MATCHED", "400")
    entry = matched["actual_rewards"][1]["id"]
    assert ok(user_client.delete(f"{path}/{entry}"))["report"]["actual"] == "80"
    assert user_client.post(path, json=body | {"unit": "CASHBACK_INR"}).status_code == 422
    early = (DAY - timedelta(days=1)).isoformat()
    assert user_client.post(path, json=body | {"credited_on": early}).status_code == 422


def test_refunds(user_client: TestClient, cards):
    plain = {"merchant_slug": "freshbasket", "category": "GROCERIES"}
    purchase = record(user_client, cards[AURORA], "15000", **plain)
    path = f"{API}/transactions/{purchase['id']}/adjustments"
    refund = {"amount": "4500", "adjustment_date": LATE_CREDIT}
    partial = ok(user_client.post(path, json=refund), 201)
    assert (partial["prediction"]["expected"], partial["refunded"]) == ("260", "4500.00")
    assert [p["kind"] for p in partial["prediction_history"]] == ["AT_TRANSACTION", "REVISED_ADJUSTMENT"]
    assert receive(user_client, partial, "263")["report"]["causes"] == ["REFUND_METHOD"]
    assert user_client.post(path, json=refund | {"amount": "10501"}).status_code == 422
    full = ok(user_client.post(path, json=refund | {"amount": "10500"}), 201)
    assert (full["report"]["status"], full["expected"]) == ("INVALIDATED_BY_REFUND", "0")
    assert full["report"]["causes"] == ["POINTS_MAY_BE_REVERSED"]
    assert user_client.post(path, json=refund).status_code == 409
    undone = ok(user_client.delete(f"{path}/{full['adjustments'][1]['id']}"))
    assert undone["prediction"]["expected"] == "260"


def test_limit_is_shared_in_purchase_order(user_client: TestClient, cards):
    first_of_month = DAY.replace(day=1)
    month = {"transaction_date": (first_of_month + timedelta(days=5)).isoformat()}
    later = record(user_client, cards[AURORA], "40000", **month)
    assert later["prediction"]["components"][1]["expected"] == "4000"
    # Entered afterwards, made before: it takes its share of the 5,000 points first.
    early = record(user_client, cards[AURORA], "20000", transaction_date=first_of_month.isoformat())
    assert early["prediction"]["components"][1]["expected"] == "2000"
    changed = ok(user_client.get(f"{API}/transactions/{later['id']}"))
    assert changed["prediction"]["components"][1]["expected"] == "3000"
    assert changed["prediction_history"][-1]["kind"] == "REVISED_CAP_ALLOCATION"
    assert user_client.delete(f"{API}/transactions/{early['id']}").status_code == 204
    restored = ok(user_client.get(f"{API}/transactions/{later['id']}"))
    assert restored["prediction"]["components"][1]["expected"] == "4000"
    assert user_client.get(f"{API}/transactions/{early['id']}").status_code == 404


def test_recorded_purchases_feed_the_next_comparison(user_client: TestClient, cards):
    today = today_ist().isoformat()
    scenario = ok(user_client.post(f"{API}/purchases/compare", json=phone()), 201)
    aurora = by_card(scenario)[AURORA]
    offer_ids = [offer["id"] for offer in aurora["published_offers"]]
    purchase = record(
        user_client, cards[AURORA], "75000", merchant_slug="shopkart", category="SMARTPHONES", original_price="80000",
        transaction_date=today, scenario_id=scenario["id"], offer_ids=offer_ids,
    )  # fmt: skip
    kinds = [p["kind"] for p in purchase["prediction_history"]]
    assert kinds == ["AT_RECOMMENDATION", "AT_TRANSACTION"]
    assert {p["expected"] for p in purchase["prediction_history"]} == {"1875"}
    assert purchase["comparison"]["notes"] == [] and purchase["group"] == "AWAITING"
    again = ok(user_client.post(f"{API}/purchases/compare", json=phone()), 201)
    assert next(iter(by_card(again))) != AURORA

    record(user_client, cards[AURORA], "30000", merchant_slug="gadgethub", transaction_date=today)
    limit = next(
        x for x in ok(user_client.get(f"{API}/purchases/limits")) if x["cap_key"] == "partner_bonus_month"
    )
    assert limit["used"] == "3000"


def test_other_card_than_recommended_is_explained(user_client: TestClient, cards):
    scenario = ok(user_client.post(f"{API}/purchases/compare", json=phone()), 201)
    purchase = record(
        user_client, cards[BOREAL], "79000", merchant_slug="shopkart", category="SMARTPHONES",
        transaction_date=today_ist().isoformat(), scenario_id=scenario["id"],
    )  # fmt: skip
    notes = purchase["comparison"]["notes"]
    assert notes[0] == "The comparison put Voyager Gold first. You paid with ClickMax."
    assert any("₹80,000" in note and "₹79,000" in note for note in notes)


def test_correcting_details_keeps_the_first_expectation(user_client: TestClient, cards):
    purchase = record(user_client, cards[AURORA])
    body = bought(cards[BOREAL], "5000", merchant_slug="cinebox", category="ENTERTAINMENT")
    del body["client_key"]
    changed = ok(user_client.patch(f"{API}/transactions/{purchase['id']}", json=body))
    assert changed["card"]["slug"] == BOREAL and changed["prediction"]["expected"] == "500"
    assert [p["expected"] for p in changed["prediction_history"]] == ["400", "500"]


def test_card_with_other_rewards_needs_new_entries(user_client: TestClient, cards):
    purchase = receive(user_client, record(user_client, cards[AURORA]), "400")
    body = bought(cards[COBALT])
    del body["client_key"]
    refused = user_client.patch(f"{API}/transactions/{purchase['id']}", json=body)
    assert refused.status_code == 422 and "user_card_id" in str(refused.json()["errors"])
    assert ok(user_client.get(f"{API}/transactions/{purchase['id']}"))["card"]["slug"] == AURORA


def test_membership_answer_changes_the_expectation(user_client: TestClient, cards):
    purchase = record(user_client, cards[COBALT], "9999", merchant_slug="shopkart")
    received = receive(user_client, purchase, "499", unit="MERCHANT_BALANCE_INR")
    assert received["report"]["causes"] == ["UNKNOWN_FACT_POSSIBLE"]
    known = answer(user_client, received, "FACT:SHOPKART_PLUS_MEMBER", "YES")
    assert (known["report"]["status"], known["expected"]) == ("MATCHED", "499")


def test_card_without_verified_rules(user_client: TestClient):
    card_id = add_cards(user_client, UNVERIFIED)[UNVERIFIED]
    purchase = record(user_client, card_id)
    assert purchase["prediction"] is None and purchase["group"] == "NOT_COVERED"
    assert receive(user_client, purchase, "120")["report"]["status"] == "INSUFFICIENT_INFORMATION"


def test_lists_and_audit(user_client: TestClient, cards):
    for amount in ("1000", "2000", "3200"):
        last = record(user_client, cards[AURORA], amount)
    receive(user_client, last, "400")
    page = ok(user_client.get(f"{API}/transactions", params={"limit": 2}))
    rest = ok(user_client.get(f"{API}/transactions", params={"limit": 2, "before": page["next_before"]}))
    assert [i["amount_charged"] for i in page["items"] + rest["items"]] == ["3200.00", "2000.00", "1000.00"]
    matched = ok(user_client.get(f"{API}/transactions", params={"status": "MATCHED"}))["items"]
    assert [i["id"] for i in matched] == [last["id"]]
    assert ok(user_client.get(f"{API}/transactions", params={"card_id": cards[BOREAL]}))["items"] == []
    audit = ok(user_client.get(f"{API}/reconciliations"))
    assert {g["key"]: g["count"] for g in audit["groups"] if g["count"]} == {"OVERDUE": 2, "CHECKED": 1}
    checked = ok(user_client.post(f"{API}/reconciliations", json={"transaction_id": last["id"]}), 201)
    assert checked["status"] == "MATCHED"
    dashboard = ok(user_client.get(f"{API}/dashboard"))
    assert dashboard["to_check"]["count"] == 2 and len(dashboard["to_check"]["items"]) == 2


def test_purchases_are_private_and_deleted_with_the_account(new_client, db: Session):
    riya, other = sign_up(new_client()), sign_up(new_client(), "other@example.com")
    purchase = receive(riya, record(riya, add_cards(riya, AURORA)[AURORA]), "400")
    for method, path in (
        ("get", f"transactions/{purchase['id']}"), ("delete", f"transactions/{purchase['id']}"),
        ("get", f"reconciliations/{purchase['report']['id']}"),
    ):  # fmt: skip
        assert getattr(other, method)(f"{API}/{path}").status_code == 404
    ok(riya.post(f"{API}/users/me/deletion", json={"password": PASSWORD}))
    assert db.scalar(select(func.count(Transaction.id))) == 0
    assert db.scalar(select(func.count(CalculationTrace.id))) == 0
    assert db.scalar(select(func.count(User.id)).where(User.email == "other@example.com")) == 1


@pytest.mark.parametrize("table", ["reward_predictions", "reward_reconciliations"])
def test_history_cannot_be_rewritten(user_client: TestClient, cards, db: Session, table: str):
    record(user_client, cards[AURORA])
    with pytest.raises(DBAPIError, match="never changed"):
        db.execute(text(f"UPDATE {table} SET sequence = 9"))  # noqa: S608


def test_daily_work(user_client: TestClient, cards, db: Session, monkeypatch: pytest.MonkeyPatch):
    today, sent = today_ist(), []
    monkeypatch.setattr(daily, "send_mail", lambda to, subject, body: sent.append((to, body)) or True)
    yesterday = {"transaction_date": (today - timedelta(days=1)).isoformat()}
    waiting = record(user_client, cards[AURORA], **yesterday)
    received = receive(user_client, waiting, "80", credited_on=today.isoformat())
    assert received["report"]["causes"] == ["BONUS_PENDING"]
    forgotten = record(user_client, cards[AURORA], "1000", merchant_slug="freshbasket")

    assert daily.recheck_ended_waits(db, today) == 0
    assert daily.recheck_ended_waits(db, today + timedelta(days=60)) == 1
    checked = ok(user_client.get(f"{API}/transactions/{waiting['id']}"))
    assert checked["report"]["causes"] == ["BASE_ONLY"]

    assert daily.send_reminders(db, today) == 0
    ok(user_client.put(f"{API}/users/me/consents", json={"REWARD_REMINDERS": True}))
    assert daily.send_reminders(db, today) == 1 and daily.send_reminders(db, today) == 0
    assert "FreshBasket" in sent[0][1] and "1,000" not in sent[0][1] and forgotten["group"] == "OVERDUE"


def test_limit_period_without_statement_day():
    assert period_bounds("STATEMENT_CYCLE", DAY, None) is None
