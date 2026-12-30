"""Receipts wait here until the user confirms them. Reading happens on this server, and files do not stay."""

import re
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import Conflict, NotFound, Unavailable, UnsupportedMedia, ValidationFailed, field_error
from app.core.hashing import jsonable
from app.core.timeutil import today_ist
from app.document_processing import images, ocr, receipt_text, shopping_link
from app.document_processing.pdf import UnreadablePdf, first_picture, pdf_pages
from app.integrations.storage import get_storage
from app.models import Merchant, MerchantAlias, Receipt, Transaction, User
from app.repositories import merchants
from app.schemas import receipts as s
from app.schemas.merchants import MerchantResponse
from app.schemas.transactions import RecordRequest, TransactionFields
from app.security.sensitive import contains_card_number
from app.services import transactions

KEEP_FOR = timedelta(days=7)
MAX_WAITING = 20
MAX_PDF_PAGES = 5
MAX_LINES = 200
FOLDER = "receipts"
ORPHAN_AFTER_SECONDS = 24 * 60 * 60


def is_enabled() -> bool:
    return get_settings().receipt_ocr_enabled and ocr.is_installed()


# --- Reading ----------------------------------------------------------------------------------------


def _known_shops(db: Session) -> dict[str, str]:
    """Names and other names of shops, as they could be printed. "(demo)" is our own addition."""
    names = {name: slug for slug, name in db.execute(select(Merchant.slug, Merchant.name))}
    rows = db.execute(select(MerchantAlias.alias, Merchant.slug).join(Merchant))
    names.update({alias: slug for alias, slug in rows})
    return {re.sub(r"\s*\(demo\)$", "", name): slug for name, slug in names.items()}


def _read(data: bytes) -> tuple[str, bytes | None, list[str]]:
    """Kind of file, the picture to show, and the lines of text."""
    kind = images.file_kind(data)
    if kind is None:
        raise UnsupportedMedia("This file type is not supported. Use a JPG, PNG, WebP or PDF")
    if kind == "PDF":
        try:
            pages = pdf_pages(data, MAX_PDF_PAGES)
        except UnreadablePdf as exc:
            raise ValidationFailed(str(exc)) from exc
        lines = [line for page in pages for line in page.splitlines()]
        if any(line.strip() for line in lines):
            return kind, None, lines
        scan = first_picture(data)
        if scan is None:
            return kind, None, []
        try:
            picture = images.clean_image(scan)
        except images.UnreadableImage:
            return kind, None, []
        return kind, picture, ocr.read_lines(picture)
    try:
        picture = images.clean_image(data)
    except images.UnreadableImage as exc:
        raise ValidationFailed(str(exc)) from exc
    return kind, picture, ocr.read_lines(picture)


def upload(db: Session, user: User, data: bytes) -> Receipt:
    if not is_enabled():
        raise Unavailable("Receipt reading is switched off. Record the purchase by hand", code="RECEIPTS_OFF")
    if not data:
        raise field_error("file", "The file is empty")
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    waiting = select(func.count(Receipt.id)).where(Receipt.user_id == user.id, Receipt.status == "WAITING")
    if (db.scalar(waiting) or 0) >= MAX_WAITING:
        raise Conflict(f"You have {MAX_WAITING} receipts waiting. Confirm or discard some first")
    kind, picture, raw = _read(data)
    lines = [receipt_text.hide_card_numbers(line.strip())[:300] for line in raw if line.strip()][:MAX_LINES]
    row = Receipt(
        user_id=user.id, kind=kind, status="WAITING", lines=lines,
        suggestion=_suggestion(receipt_text.suggest(lines, _known_shops(db), today_ist())),
        expires_on=today_ist() + KEEP_FOR,
        storage_key=get_storage().save(FOLDER, picture, ".jpg") if picture else None,
    )  # fmt: skip
    db.add(row)
    try:
        db.commit()
    except Exception:
        get_storage().delete(row.storage_key)
        raise
    return row


def _suggestion(found: receipt_text.Suggestion) -> dict:
    values = {name: jsonable(getattr(found, name)) for name in found.__dataclass_fields__}
    return {
        key: value
        for key, value in values.items()
        if value and not (isinstance(value, str) and contains_card_number(value))
    }


# --- Showing ----------------------------------------------------------------------------------------


def get(db: Session, user: User, receipt_id: UUID, *, lock: bool = False) -> Receipt:
    query = select(Receipt).where(Receipt.id == receipt_id, Receipt.user_id == user.id)
    row = db.scalar(query.with_for_update().execution_options(populate_existing=True) if lock else query)
    if row is None:
        raise NotFound("Receipt not found")
    return row


def _describe_suggestion(db: Session, row: Receipt) -> s.ReceiptSuggestion:
    slug = row.suggestion.get("merchant_slug")
    merchant = merchants.by_slug(db, slug) if slug else None
    return s.ReceiptSuggestion.model_validate(
        {
            **{k: row.suggestion.get(k) for k in ("amount", "purchase_date", "product")},
            "merchant_name": merchant.name if merchant else row.suggestion.get("merchant_name"),
            "merchant": MerchantResponse.model_validate(merchant) if merchant else None,
        }
    )


def _summary(row: Receipt, suggestion: s.ReceiptSuggestion) -> s.ReceiptSummary:
    return s.ReceiptSummary.model_validate(
        {
            "id": row.id, "status": row.status, "kind": row.kind, "amount": suggestion.amount,
            "title": suggestion.merchant_name or "Receipt", "created_at": row.created_at,
            "expires_on": row.expires_on,
        }
    )  # fmt: skip


def describe(db: Session, row: Receipt) -> s.ReceiptResponse:
    suggestion = _describe_suggestion(db, row)
    return s.ReceiptResponse(
        **_summary(row, suggestion).model_dump(), has_picture=row.storage_key is not None,
        was_read=bool(row.lines), lines=row.lines, suggestion=suggestion, transaction_id=row.transaction_id,
    )  # fmt: skip


def listing(db: Session, user: User) -> s.ReceiptList:
    rows = db.scalars(
        select(Receipt)
        .where(Receipt.user_id == user.id, Receipt.status == "WAITING")
        .order_by(Receipt.id.desc())
    )
    return s.ReceiptList(
        is_enabled=is_enabled(), items=[_summary(row, _describe_suggestion(db, row)) for row in rows]
    )


def picture(db: Session, user: User, receipt_id: UUID) -> bytes:
    row = get(db, user, receipt_id)
    if row.storage_key is None:
        raise NotFound("There is no picture")
    try:
        return get_storage().read(row.storage_key)
    except FileNotFoundError:
        raise NotFound("There is no picture") from None


# --- Finishing --------------------------------------------------------------------------------------


def confirm(db: Session, user: User, receipt_id: UUID, data: TransactionFields) -> Transaction:
    """Creates the purchase once, then keeps nothing of the receipt except the link to it."""
    row = get(db, user, receipt_id, lock=True)
    if row.transaction_id:
        return transactions.get(db, user, row.transaction_id)
    # The receipt id is the key of the purchase, so confirming twice cannot create two purchases.
    transaction = transactions.record(
        db, user, RecordRequest.model_validate({**data.model_dump(), "client_key": row.id})
    )
    row = get(db, user, receipt_id, lock=True)
    key = row.storage_key
    row.status, row.transaction_id = "CONFIRMED", transaction.id
    row.storage_key, row.lines, row.suggestion = None, [], {}
    db.commit()
    get_storage().delete(key)
    return transactions.get(db, user, transaction.id)


def discard(db: Session, user: User, receipt_id: UUID) -> None:
    row = get(db, user, receipt_id, lock=True)
    if row.status == "CONFIRMED":
        raise Conflict("This receipt already became a purchase")
    key = row.storage_key
    db.delete(row)
    db.commit()
    get_storage().delete(key)


def remove_expired(db: Session, today: date) -> int:
    rows = db.scalars(select(Receipt).where(Receipt.status == "WAITING", Receipt.expires_on < today)).all()
    keys = [row.storage_key for row in rows]
    for row in rows:
        db.delete(row)
    db.commit()
    storage = get_storage()
    for key in keys:
        storage.delete(key)
    known = set(db.scalars(select(Receipt.storage_key).where(Receipt.storage_key.is_not(None))))
    for key in storage.older_than(FOLDER, ORPHAN_AFTER_SECONDS):
        if key not in known:
            storage.delete(key)
    return len(rows)


# --- Shopping links ---------------------------------------------------------------------------------


def read_link(db: Session, url: str) -> s.ShoppingLinkResponse:
    """Recognises the shop from the address. Nothing is fetched, so there is no price."""
    link = shopping_link.read_link(url)
    if link is None:
        raise field_error("url", "Enter a web address, for example https://www.shop.in/phone")
    rows = db.scalars(select(Merchant).where(Merchant.primary_domain.is_not(None)))
    merchant = next(
        (m for m in rows if m.primary_domain and shopping_link.belongs_to(link.host, m.primary_domain)), None
    )
    product = None if link.product and contains_card_number(link.product) else link.product
    return s.ShoppingLinkResponse(
        host=link.host,
        merchant=MerchantResponse.model_validate(merchant) if merchant else None,
        product=product,
    )
