import io
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.timeutil import today_ist
from app.document_processing import ocr
from app.models import Base, Receipt, Transaction
from app.services import daily, export
from tests.conftest import PASSWORD, sign_up
from tests.test_purchases import API, AURORA, add_cards, ok, phone
from tests.test_transactions import receive, record

DAY = today_ist() - timedelta(days=3)
TEXT = [
    "StyleStreet", "Tax Invoice", f"Date: {DAY:%d/%m/%Y}", "Item        Price", "Blue Shirt     3,200.00",
    "Sub Total     3,200.00", "Grand Total     3,200.00", "VISA XXXX XXXX 1234",
]  # fmt: skip


def picture(lines=TEXT, kind: str = "PNG", **options) -> bytes:
    image = Image.new("RGB", (900, 90 * len(lines) + 80), "white")
    draw, font = ImageDraw.Draw(image), ImageFont.load_default(44)
    for index, line in enumerate(lines):
        draw.text((40, 40 + 90 * index), line, fill="black", font=font)
    output = io.BytesIO()
    image.save(output, kind, **options)
    return output.getvalue()


def text_pdf(lines=TEXT) -> bytes:
    """A small PDF with a text layer, written by hand."""
    shown = " ".join(f"({line}) Tj 0 -20 Td" for line in lines)
    stream = f"BT /F1 12 Tf 50 750 Td {shown} ET"
    objects = [
        "<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
        "<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
        f"<</Length {len(stream)}>>stream\n{stream}\nendstream",
        "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]  # fmt: skip
    body, offsets = "%PDF-1.4\n", []
    for number, item in enumerate(objects, start=1):
        offsets.append(len(body))
        body += f"{number} 0 obj{item}endobj\n"
    start = len(body)
    body += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    body += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    body += f"trailer<</Size {len(objects) + 1}/Root 1 0 R>>\nstartxref\n{start}\n%%EOF"
    return body.encode()


def upload(client: TestClient, data: bytes, status: int = 201, name: str = "receipt.png") -> dict:
    return ok(client.post(f"{API}/receipts/upload", files={"file": (name, data)}), status)


def files() -> list[Path]:
    return list((Path(get_settings().storage_dir) / "receipts").glob("*"))


def confirmation(card_id: str, **changes) -> dict:
    return {
        "user_card_id": card_id, "merchant_slug": "stylestreet", "category": "FASHION",
        "transaction_date": DAY.isoformat(), "amount_charged": "3200",
    } | changes  # fmt: skip


@pytest.fixture(autouse=True)
def no_files():
    for file in files():
        file.unlink()


def test_photo_becomes_a_purchase(user_client: TestClient, db: Session):
    cards = add_cards(user_client, AURORA)
    receipt = upload(user_client, picture())
    suggestion = receipt["suggestion"]
    assert suggestion["merchant"]["slug"] == "stylestreet" and suggestion["amount"] == "3200.00"
    assert suggestion["purchase_date"] == DAY.isoformat() and "card" not in str(suggestion).lower()
    assert receipt["was_read"] and receipt["has_picture"] and "1234" not in " ".join(receipt["lines"])
    assert db.scalar(select(func.count(Transaction.id))) == 0 and len(files()) == 1

    path = f"{API}/receipts/{receipt['id']}"
    shown = user_client.get(f"{path}/picture")
    assert shown.headers["content-type"] == "image/jpeg" and shown.content.startswith(b"\xff\xd8\xff")
    assert [r["id"] for r in ok(user_client.get(f"{API}/receipts"))["items"]] == [receipt["id"]]

    missing = user_client.post(
        f"{path}/confirm", json={k: v for k, v in confirmation("x").items() if k != "user_card_id"}
    )
    assert missing.status_code == 422 and "user_card_id" in str(missing.json()["errors"])
    wrong = user_client.post(f"{path}/confirm", json=confirmation(cards[AURORA], category="NOPE"))
    assert wrong.status_code == 422 and len(files()) == 1
    first = ok(user_client.post(f"{path}/confirm", json=confirmation(cards[AURORA])), 201)
    again = ok(user_client.post(f"{path}/confirm", json=confirmation(cards[AURORA])), 201)
    assert first["id"] == again["id"] and first["prediction"]["expected"] == "400"
    assert db.scalar(select(func.count(Transaction.id))) == 1 and files() == []
    done = ok(user_client.get(path))
    assert (done["status"], done["transaction_id"], done["lines"]) == ("CONFIRMED", first["id"], [])
    assert user_client.get(f"{path}/picture").status_code == 404
    assert user_client.delete(path).status_code == 409
    assert ok(user_client.get(f"{API}/receipts"))["items"] == []
    assert user_client.delete(f"{API}/transactions/{first['id']}").status_code == 204
    assert user_client.get(path).status_code == 404


def test_pdf_text_is_read_and_the_file_is_not_kept(user_client: TestClient):
    receipt = upload(user_client, text_pdf(), name="bill.pdf")
    assert (receipt["kind"], receipt["has_picture"], receipt["suggestion"]["amount"]) == (
        "PDF",
        False,
        "3200.00",
    )
    assert receipt["suggestion"]["product"] == "Blue Shirt" and files() == []


def test_scanned_pdf_is_read_as_a_picture(user_client: TestClient):
    receipt = upload(user_client, picture(kind="PDF"), name="scan.pdf")
    assert (
        receipt["kind"] == "PDF" and receipt["has_picture"] and receipt["suggestion"]["amount"] == "3200.00"
    )


def test_hidden_data_is_removed_from_pictures(user_client: TestClient):
    exif = Image.Exif()
    exif[0x010E] = "secret place"
    receipt = upload(user_client, picture(["Total 50"], "JPEG", exif=exif) + b"trailing <script>")
    shown = user_client.get(f"{API}/receipts/{receipt['id']}/picture").content
    assert b"secret place" not in shown and b"script" not in shown


@pytest.mark.parametrize(
    ("data", "status"),
    [
        (b"GIF89a....", 415), (b"<html>", 415), (b"MZ\x90", 415), (b"", 422), (b"\x89PNG\r\n\x1a\nbroken", 422),
        (b"%PDF-1.4 broken", 422), (b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024), 413),
    ],
)  # fmt: skip
def test_other_files_are_refused(user_client: TestClient, db: Session, data, status):
    # A harmless name does not help.
    assert (
        user_client.post(f"{API}/receipts/upload", files={"file": ("a.png", data, "image/png")}).status_code
        == status
    )
    assert db.scalar(select(func.count(Receipt.id))) == 0 and files() == []


def test_unreadable_picture_still_opens_the_form(user_client: TestClient, monkeypatch):
    def fail():
        raise RuntimeError("no model")

    monkeypatch.setattr(ocr, "_reader", fail)
    receipt = upload(user_client, picture())
    assert (
        receipt["was_read"] is False
        and receipt["title"] == "Receipt"
        and receipt["suggestion"]["amount"] is None
    )


def test_reading_can_be_switched_off(user_client: TestClient, monkeypatch):
    monkeypatch.setattr(get_settings(), "receipt_ocr_enabled", False)
    assert ok(user_client.get(f"{API}/receipts"))["is_enabled"] is False
    refused = user_client.post(f"{API}/receipts/upload", files={"file": ("a.png", picture())})
    assert (refused.status_code, refused.json()["code"]) == (503, "RECEIPTS_OFF")


def test_receipts_are_private_and_can_be_discarded(user_client: TestClient, new_client):
    receipt = upload(user_client, picture(["Total 50"]))
    other = sign_up(new_client(), "other@example.com")
    path = f"{API}/receipts/{receipt['id']}"
    assert other.get(path).status_code == other.get(f"{path}/picture").status_code == 404
    assert other.delete(path).status_code == 404
    assert user_client.delete(path).status_code == 204 and files() == []


def test_receipts_do_not_stay(user_client: TestClient, db: Session):
    upload(user_client, picture(["Total 50"]))
    assert daily.remove_old_receipts(db, today_ist() + timedelta(days=7)) == 0 and len(files()) == 1
    assert daily.remove_old_receipts(db, today_ist() + timedelta(days=8)) == 1 and files() == []
    upload(user_client, picture(["Total 60"]))
    ok(user_client.post(f"{API}/users/me/deletion", json={"password": PASSWORD}))
    assert files() == []


def test_shopping_link(user_client: TestClient):
    def parse(url: str):
        return user_client.post(f"{API}/shopping-links/parse", json={"url": url})

    known = ok(parse("https://m.shopkart.example/nova-phone-12/p/99"))
    assert known["merchant"]["slug"] == "shopkart" and known["product"] == "Nova Phone 12"
    unknown = ok(parse("https://corner.shop/blue-kettle"))
    assert unknown["merchant"] is None and unknown["host"] == "corner.shop"
    assert parse("javascript:alert(1)").status_code == 422


def test_export_contains_every_personal_table(user_client: TestClient, db: Session, new_client):
    cards = add_cards(user_client, AURORA)
    ok(user_client.post(f"{API}/purchases/compare", json=phone()), 201)
    receive(user_client, record(user_client, cards[AURORA]), "400")
    upload(user_client, picture(["Total 50"]))
    record(other := sign_up(new_client(), "other@example.com"), add_cards(other, AURORA)[AURORA])
    response = user_client.get(f"{API}/users/me/export")
    assert "attachment" in response.headers["content-disposition"]
    data = ok(response)
    assert data["profile"]["email"] == "riya@example.com" and data["cards"][0]["name"] == "Voyager Gold"
    counts = {name: len(data[name]) for name in ("purchases", "received_rewards", "comparisons", "receipts")}
    assert set(counts.values()) == {1} and data["comparison_results"] and data["expected_rewards"]
    assert "password" not in response.text and "other@example.com" not in response.text

    # A new table with personal data must be added to the export.
    covered = {m.__tablename__ for m in export.OWNED.values()} | {
        m.__tablename__ for m, _, _ in export.PARTS.values()
    }
    private = {
        table.name for table in Base.metadata.tables.values()
        for key in table.foreign_keys if key.column.table.name in ("users", "user_transactions", "purchase_scenarios")
    }  # fmt: skip
    assert private - covered == {"auth_sessions", "account_tokens"}
