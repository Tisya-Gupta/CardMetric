from fastapi import APIRouter

from app.api.dependencies.auth import CurrentUser, Db
from app.schemas.purchases import ValuateRequest, ValuationResponse
from app.services import valuation

router = APIRouter(prefix="/rewards", tags=["rewards"])


@router.post("/valuate")
def valuate(data: ValuateRequest, user: CurrentUser, db: Db) -> ValuationResponse:
    return valuation.valuate(db, user, data)
