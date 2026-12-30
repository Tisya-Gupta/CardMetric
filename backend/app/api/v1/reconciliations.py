from uuid import UUID

from fastapi import APIRouter

from app.api.dependencies.auth import CurrentUser, Db, rate_limit
from app.schemas import transactions as s
from app.services import transactions as service

router = APIRouter(prefix="/reconciliations", tags=["reward verification"])
writes = rate_limit("transactions", 120)


@router.get("")
def audit(user: CurrentUser, db: Db) -> s.AuditResponse:
    return service.audit(db, user)


@router.post("", status_code=201, dependencies=[writes])
def check_again(data: s.RecheckRequest, user: CurrentUser, db: Db) -> s.ReportResponse:
    row = service.recheck(db, user, data.transaction_id)
    return service.report_response(row, row.reconciliations[-1])


@router.get("/{report_id}")
def read(report_id: UUID, user: CurrentUser, db: Db) -> s.ReportResponse:
    return service.report_response(*service.reconciliation(db, user, report_id))


@router.post("/{report_id}/answers", status_code=201, dependencies=[writes])
def answer(report_id: UUID, data: s.RepliesRequest, user: CurrentUser, db: Db) -> s.TransactionResponse:
    return service.describe(db, user, service.answer(db, user, report_id, data.answers))
