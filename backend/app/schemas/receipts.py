from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.base import Money, Request, Response
from app.schemas.merchants import MerchantResponse


class ReceiptSuggestion(Response):
    """What we think the receipt says. The user checks every value. There is no card on purpose."""

    merchant_name: str | None = None
    merchant: MerchantResponse | None = None
    amount: Money | None = None
    purchase_date: date | None = None
    product: str | None = None


class ReceiptSummary(Response):
    id: UUID
    status: Literal["WAITING", "CONFIRMED"]
    kind: Literal["IMAGE", "PDF"]
    title: str
    amount: Money | None
    created_at: datetime
    expires_on: date


class ReceiptResponse(ReceiptSummary):
    has_picture: bool
    was_read: bool
    lines: list[str]
    suggestion: ReceiptSuggestion
    transaction_id: UUID | None


class ReceiptList(Response):
    is_enabled: bool
    items: list[ReceiptSummary]


class ShoppingLinkRequest(Request):
    url: str = Field(min_length=4, max_length=2000)


class ShoppingLinkResponse(Response):
    host: str
    merchant: MerchantResponse | None
    product: str | None
