from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Response, UploadFile

from app.api.dependencies.auth import CurrentUser, Db, rate_limit
from app.core.config import get_settings
from app.core.errors import PayloadTooLarge
from app.schemas import receipts as s
from app.schemas.transactions import TransactionFields, TransactionResponse
from app.services import receipts as service
from app.services import transactions

router = APIRouter(prefix="/receipts", tags=["receipts"])


@router.get("")
def list_receipts(user: CurrentUser, db: Db) -> s.ReceiptList:
    return service.listing(db, user)


@router.post("/upload", status_code=201, dependencies=[rate_limit("receipts", 10)])
def upload(user: CurrentUser, db: Db, file: Annotated[UploadFile, File()]) -> s.ReceiptResponse:
    limit = get_settings().receipt_max_bytes
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise PayloadTooLarge(f"The file is larger than {limit // (1024 * 1024)} MB")
    return service.describe(db, service.upload(db, user, data))


@router.get("/{receipt_id}")
def read(receipt_id: UUID, user: CurrentUser, db: Db) -> s.ReceiptResponse:
    return service.describe(db, service.get(db, user, receipt_id))


@router.get("/{receipt_id}/picture", response_class=Response)
def picture(receipt_id: UUID, user: CurrentUser, db: Db) -> Response:
    """Always a JPEG that we made ourselves, never the uploaded file."""
    return Response(service.picture(db, user, receipt_id), media_type="image/jpeg")


@router.post("/{receipt_id}/confirm", status_code=201, dependencies=[rate_limit("transactions", 120)])
def confirm(receipt_id: UUID, data: TransactionFields, user: CurrentUser, db: Db) -> TransactionResponse:
    return transactions.describe(db, user, service.confirm(db, user, receipt_id, data))


@router.delete("/{receipt_id}", status_code=204)
def discard(receipt_id: UUID, user: CurrentUser, db: Db) -> None:
    service.discard(db, user, receipt_id)
