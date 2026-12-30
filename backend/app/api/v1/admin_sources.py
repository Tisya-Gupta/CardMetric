from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import CurrentAdmin, Db, Editor
from app.api.v1.admin_catalogue import citation, describe
from app.core.config import get_settings
from app.core.errors import PayloadTooLarge, ValidationFailed
from app.models import ExtractionCandidate, SourceDocument
from app.schemas import admin as s
from app.services.admin import sources

router = APIRouter(prefix="/admin", tags=["admin"])


def _pending(db: Session) -> dict[UUID, int]:
    rows = db.execute(
        select(ExtractionCandidate.source_document_id, func.count())
        .where(ExtractionCandidate.review_status == "PENDING")
        .group_by(ExtractionCandidate.source_document_id)
    )
    return {document_id: count for document_id, count in rows}


def _item(document: SourceDocument, pending: dict[UUID, int]) -> s.SourceListItem:
    return s.SourceListItem(
        id=document.id, title=document.title, url=document.url, page_count=len(document.pages),
        issuer=document.issuer.name if document.issuer else None, retrieved_at=document.retrieved_at,
        pending_candidates=pending.get(document.id, 0), is_demo=document.is_demo,
    )  # fmt: skip


def _details(db: Session, document: SourceDocument) -> s.SourceDetails:
    candidates = db.scalars(
        select(ExtractionCandidate)
        .where(ExtractionCandidate.source_document_id == document.id)
        .order_by(ExtractionCandidate.page, ExtractionCandidate.created_at, ExtractionCandidate.id)
    )
    return s.SourceDetails(
        **_item(document, _pending(db)).model_dump(),
        pages=document.pages,
        candidates=[s.CandidateResponse.model_validate(c) for c in candidates],
    )


@router.get("/sources")
def list_sources(admin: CurrentAdmin, db: Db) -> list[s.SourceListItem]:
    pending = _pending(db)
    rows = db.scalars(select(SourceDocument).order_by(SourceDocument.retrieved_at.desc()).limit(200))
    return [_item(row, pending) for row in rows]


@router.post("/sources/text", status_code=201)
def add_text_source(data: s.TextSourceRequest, admin: Editor, db: Db) -> s.SourceDetails:
    document = sources.add_document(
        db, admin, title=data.title, url=data.url, issuer_id=data.issuer_id, text=data.text
    )
    return _details(db, document)


@router.post("/sources/pdf", status_code=201)
def add_pdf_source(
    admin: Editor,
    db: Db,
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form(min_length=3, max_length=200)],
    url: Annotated[str, Form(max_length=500)],
    issuer_id: Annotated[UUID | None, Form()] = None,
) -> s.SourceDetails:
    try:
        TypeAdapter(s.HttpsUrl).validate_python(url)
    except ValidationError as exc:
        raise ValidationFailed(
            errors=[{"field": "url", "message": "Enter an official https:// address"}]
        ) from exc
    limit = get_settings().source_max_bytes
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise PayloadTooLarge("The file is larger than 10 MB")
    return _details(db, sources.add_document(db, admin, title=title, url=url, issuer_id=issuer_id, pdf=data))


@router.get("/sources/{document_id}")
def read_source(document_id: UUID, admin: CurrentAdmin, db: Db) -> s.SourceDetails:
    return _details(db, sources.get(db, document_id))


@router.post("/sources/{document_id}/extract")
def extract(document_id: UUID, admin: Editor, db: Db) -> s.SourceDetails:
    document = sources.get(db, document_id)
    sources.run_extraction(db, admin, document)
    return _details(db, document)


@router.post("/sources/{document_id}/citations", status_code=201)
def add_citation(document_id: UUID, data: s.CitationRequest, admin: Editor, db: Db) -> s.CitationResponse:
    document = sources.get(db, document_id)
    created = sources.add_citation(db, admin, document, page=data.page, quote=data.quote, note=data.note)
    db.commit()
    return citation(created)


@router.post("/candidates/{candidate_id}/accept")
def accept_candidate(
    candidate_id: UUID, data: s.AcceptCandidateRequest, admin: Editor, db: Db
) -> s.VersionDetails:
    version = sources.accept_candidate(db, admin, candidate_id, data.rule_version_id, data.proposed)
    return describe(db, admin, version)


@router.post("/candidates/{candidate_id}/reject")
def reject_candidate(candidate_id: UUID, admin: Editor, db: Db) -> s.CandidateResponse:
    return s.CandidateResponse.model_validate(sources.reject_candidate(db, admin, candidate_id))
