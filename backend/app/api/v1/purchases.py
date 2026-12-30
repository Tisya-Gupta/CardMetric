from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.dependencies.auth import CurrentUser, Db, rate_limit
from app.core.timeutil import today_ist
from app.schemas import purchases as s
from app.services import purchases

router = APIRouter(prefix="/purchases", tags=["purchases"])


@router.post("/compare", status_code=201, dependencies=[rate_limit("compare", 60)])
def compare(data: s.CompareRequest, user: CurrentUser, db: Db) -> s.ScenarioResponse:
    return purchases.describe_scenario(db, purchases.compare(db, user, data))


@router.get("/history")
def history(
    user: CurrentUser, db: Db, before: UUID | None = None, limit: Annotated[int, Query(ge=1, le=50)] = 20
) -> s.ScenarioPage:
    return purchases.history(db, user, before, limit)


@router.get("/limits")
def limits(user: CurrentUser, db: Db, on: date | None = None) -> list[s.LimitResponse]:
    return purchases.limits(db, user, on or today_ist())


@router.get("/{scenario_id}")
def read_comparison(scenario_id: UUID, user: CurrentUser, db: Db) -> s.ScenarioResponse:
    return purchases.describe_scenario(db, purchases.get(db, user, scenario_id))


@router.post("/{scenario_id}/answers", status_code=201, dependencies=[rate_limit("compare", 60)])
def answer(scenario_id: UUID, data: s.AnswersRequest, user: CurrentUser, db: Db) -> s.ScenarioResponse:
    return purchases.describe_scenario(db, purchases.answer(db, user, scenario_id, data.answers))


@router.get("/{scenario_id}/options/{option_id}/explanation")
def explanation(scenario_id: UUID, option_id: UUID, user: CurrentUser, db: Db) -> s.ExplanationResponse:
    return purchases.explanation(db, user, scenario_id, option_id)


@router.post("/{scenario_id}/options/{option_id}/reword", dependencies=[rate_limit("reword", 10)])
def reword(scenario_id: UUID, option_id: UUID, user: CurrentUser, db: Db) -> s.ExplanationResponse:
    return purchases.reword(db, user, scenario_id, option_id)
