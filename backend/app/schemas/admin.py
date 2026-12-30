from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, Field

from app.engines.rules.models import RuleContent
from app.schemas.base import Request, Response


def _https(url: str) -> str:
    if not url.startswith("https://") or " " in url or len(url) < 12:
        raise ValueError("Enter an official https:// address")
    return url


HttpsUrl = Annotated[str, Field(max_length=500), AfterValidator(_https)]


class IssuerRequest(Request):
    name: str = Field(min_length=2, max_length=80)
    short_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{1,29}$")
    website_url: HttpsUrl | None = None


class AdminIssuer(Response):
    id: UUID
    name: str
    short_code: str
    website_url: str | None
    is_demo: bool


class CardRequest(Request):
    issuer_id: UUID
    name: str = Field(min_length=2, max_length=100)
    network: Literal["VISA", "MASTERCARD", "RUPAY", "AMEX", "DINERS"]
    summary: str = Field(default="", max_length=240)
    official_product_url: HttpsUrl
    official_terms_url: HttpsUrl | None = None


class CardUpdateRequest(Request):
    summary: str | None = Field(default=None, max_length=240)
    status: Literal["ACTIVE", "CLOSED_TO_NEW", "RETIRED"] | None = None
    official_product_url: HttpsUrl | None = None
    official_terms_url: HttpsUrl | None = None


class VersionListItem(Response):
    id: UUID
    version_number: int
    status: str
    change_reason: str
    change_summary: str
    valid_from: date | None
    valid_to: date | None
    created_at: datetime


class AdminCard(Response):
    id: UUID
    slug: str
    name: str
    issuer: str
    network: str
    status: str
    summary: str
    is_demo: bool
    official_product_url: str
    official_terms_url: str | None
    current_version: int | None
    last_verified_on: date | None
    is_stale: bool


class AdminCardDetails(AdminCard):
    versions: list[VersionListItem]


class CreateVersionRequest(Request):
    change_reason: Literal["INITIAL", "ISSUER_CHANGE", "CORRECTION"]
    change_summary: str = Field(min_length=3, max_length=400)
    clone_from: UUID | None = None


class RejectRequest(Request):
    reason: str = Field(min_length=5, max_length=400)


class PublishRequest(Request):
    valid_from: date | None = None
    valid_to: date | None = None


class VerifyRequest(Request):
    notes: str = Field(default="", max_length=400)


class Problem(Response):
    where: str
    message: str


class Change(Response):
    kind: Literal["ADDED", "REMOVED", "CHANGED"]
    item: str
    key: str
    detail: str


class CitationResponse(Response):
    id: UUID
    source_document_id: UUID
    document_title: str
    url: str
    page: int
    quoted_text: str
    quote_verified: bool
    reviewer_note: str


class VersionDetails(VersionListItem):
    card_id: UUID
    card_name: str
    content: RuleContent
    content_hash: str | None
    rejection_reason: str | None
    author: str
    reviewer: str | None
    can_review: bool
    problems: list[Problem]
    changes: list[Change]
    citations: list[CitationResponse]
    last_verified_on: date | None


class TextSourceRequest(Request):
    title: str = Field(min_length=3, max_length=200)
    url: HttpsUrl
    issuer_id: UUID | None = None
    text: str = Field(min_length=20, max_length=200_000)


class CitationRequest(Request):
    page: int = Field(ge=1)
    quote: str = Field(min_length=8, max_length=2000)
    note: str = Field(default="", max_length=400)


class SourceListItem(Response):
    id: UUID
    title: str
    url: str
    issuer: str | None
    retrieved_at: datetime
    page_count: int
    pending_candidates: int
    is_demo: bool


class CandidateResponse(Response):
    id: UUID
    candidate_type: str
    proposed: dict[str, Any]
    quote: str
    page: int
    checks: dict[str, bool]
    triage: Literal["GREEN", "AMBER", "RED"]
    extractor: str
    review_status: str


class SourceDetails(SourceListItem):
    pages: list[str]
    candidates: list[CandidateResponse]


class AcceptCandidateRequest(Request):
    rule_version_id: UUID
    proposed: dict[str, Any] | None = None


class AuditEntry(Response):
    id: int
    occurred_at: datetime
    actor_type: str
    actor: str | None
    action: str
    entity_type: str
    entity_id: UUID | None
    details: dict[str, Any]


class AuditPage(Response):
    items: list[AuditEntry]
    next_before: int | None


class AuditIntegrity(Response):
    entries_checked: int
    intact: bool
    first_broken_id: int | None
