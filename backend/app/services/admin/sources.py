import hashlib
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound, UnsupportedMedia, ValidationFailed
from app.core.timeutil import utc_now
from app.document_processing.extraction.assisted import extract
from app.document_processing.extraction.candidates import MODELS, check
from app.document_processing.extraction.quotes import quote_found
from app.document_processing.pdf import UnreadablePdf, pdf_pages
from app.engines.rules.models import RuleContent
from app.integrations.llm import get_language_model
from app.integrations.storage import get_storage
from app.models import AdminUser, CardRuleVersion, ExtractionCandidate, SourceCitation, SourceDocument
from app.repositories import knowledge
from app.services import audit
from app.services.admin import rule_versions


def get(db: Session, document_id: UUID) -> SourceDocument:
    document = db.get(SourceDocument, document_id)
    if document is None:
        raise NotFound("Source document not found")
    return document


def add_document(
    db: Session, admin: AdminUser, *, title: str, url: str, issuer_id: UUID | None,
    pdf: bytes | None = None, text: str | None = None, is_demo: bool = False,
) -> SourceDocument:  # fmt: skip
    """Register an official document as a PDF or as text copied from its page. Nothing is fetched."""
    if pdf is not None:
        if not pdf.startswith(b"%PDF-"):
            raise UnsupportedMedia("Upload a PDF file")
        try:
            pages = pdf_pages(pdf)
        except UnreadablePdf as exc:
            raise ValidationFailed(str(exc)) from exc
        data = pdf
    elif text and text.strip():
        pages, data = [p.strip() for p in text.split("\f")], text.encode()
    else:
        raise ValidationFailed("Upload a PDF or paste the text of the page")

    digest = hashlib.sha256(data).hexdigest()
    if db.scalar(select(SourceDocument.id).where(SourceDocument.content_sha256 == digest)):
        raise Conflict("This document is already registered")
    document = SourceDocument(
        issuer_id=issuer_id, title=title, url=url, is_demo=is_demo, pages=pages, byte_size=len(data),
        retrieval_method="UPLOAD" if pdf is not None else "MANUAL_TEXT", retrieved_at=utc_now(),
        content_sha256=digest, created_by=admin.id,
        storage_key=get_storage().save("sources", data, ".pdf") if pdf is not None else None,
    )  # fmt: skip
    db.add(document)
    db.flush()
    audit.record(
        db, action="SOURCE.ADD", entity_type="source_document", entity_id=document.id, actor_type="ADMIN",
        actor_id=admin.id, details={"title": title, "sha256": digest},
    )  # fmt: skip
    db.commit()
    return document


def add_citation(
    db: Session, admin: AdminUser, document: SourceDocument, *, page: int, quote: str, note: str = ""
) -> SourceCitation:
    if not 1 <= page <= len(document.pages):
        raise ValidationFailed(
            errors=[{"field": "page", "message": f"The document has {len(document.pages)} pages"}]
        )
    citation = SourceCitation(
        source_document_id=document.id, page=page, quoted_text=quote, reviewer_note=note,
        quote_verified=quote_found(quote, document.pages[page - 1]), created_by=admin.id,
    )  # fmt: skip
    citation.document = document
    db.add(citation)
    db.flush()
    return citation


def run_extraction(db: Session, admin: AdminUser, document: SourceDocument) -> int:
    """Replaces earlier unreviewed proposals. Reviewed ones stay as history."""
    if not any(page.strip() for page in document.pages):
        raise ValidationFailed("This document has no readable text. Enter the rules by hand")
    candidates, extractor = extract(document.pages, get_language_model())
    for old in db.scalars(
        select(ExtractionCandidate).where(
            ExtractionCandidate.source_document_id == document.id,
            ExtractionCandidate.review_status == "PENDING",
        )
    ):
        db.delete(old)
    for item in candidates:
        db.add(
            ExtractionCandidate(
                source_document_id=document.id,
                candidate_type=item.candidate_type,
                proposed=item.proposed,
                quote=item.quote,
                page=item.page,
                checks=item.checks,
                triage=item.triage,
                extractor=extractor,
            )
        )
    audit.record(
        db, action="SOURCE.EXTRACT", entity_type="source_document", entity_id=document.id, actor_type="ADMIN",
        actor_id=admin.id, details={"candidates": len(candidates), "extractor": extractor},
    )  # fmt: skip
    db.commit()
    return len(candidates)


def _candidate(db: Session, candidate_id: UUID) -> ExtractionCandidate:
    candidate = db.scalar(
        select(ExtractionCandidate).where(ExtractionCandidate.id == candidate_id).with_for_update()
    )
    if candidate is None:
        raise NotFound("Candidate not found")
    if candidate.review_status != "PENDING":
        raise Conflict("This candidate was already reviewed")
    return candidate


def reject_candidate(db: Session, admin: AdminUser, candidate_id: UUID) -> ExtractionCandidate:
    candidate = _candidate(db, candidate_id)
    candidate.review_status, candidate.reviewed_by = "REJECTED", admin.id
    db.commit()
    return candidate


_TARGETS = {
    "EARN_RULE": ("earn_rules", "rule_key"),
    "EXCLUSION": ("exclusion_rules", "rule_key"),
    "CAP": ("caps", "cap_key"),
    "FEE": ("fees", "fee_key"),
    "REDEMPTION": ("redemption_options", "option_key"),
}


def accept_candidate(
    db: Session, admin: AdminUser, candidate_id: UUID, version_id: UUID, proposed: dict[str, Any] | None
) -> CardRuleVersion:
    """Copies a proposal, with any corrections, into a draft and cites its quote."""
    candidate = _candidate(db, candidate_id)
    document = get(db, candidate.source_document_id)
    values = {**(proposed if proposed is not None else candidate.proposed)}
    values.pop("citation_id", None)
    rechecked = check(candidate.candidate_type, values, candidate.quote, candidate.page, document.pages)  # type: ignore[arg-type]
    if not rechecked.checks["schema_valid"]:
        raise ValidationFailed("Complete the missing details before accepting this rule")
    if not rechecked.checks["quote_found"]:
        raise ValidationFailed("The quote is not in the document, so this proposal cannot be accepted")

    version = rule_versions.get(db, version_id, lock=True)
    content = knowledge.content_from_version(version)
    attribute, key = _TARGETS[candidate.candidate_type]
    existing = getattr(content, attribute)
    taken = {getattr(item, key) for item in existing}
    wanted, suffix = values[key], 2
    while values[key] in taken:
        values[key] = f"{wanted}_{suffix}"
        suffix += 1
    citation = add_citation(db, admin, document, page=candidate.page, quote=candidate.quote)
    item = MODELS[candidate.candidate_type].validate_python({**values, "citation_id": citation.id})
    updated = RuleContent.model_validate({**dict(content), attribute: (*existing, item)})
    candidate.review_status, candidate.reviewed_by = "ACCEPTED", admin.id
    candidate.rule_version_id, candidate.checks = version.id, rechecked.checks
    candidate.proposed = values
    return rule_versions.save_content(db, admin, version.id, updated)
