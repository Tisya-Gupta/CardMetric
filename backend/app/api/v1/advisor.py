from uuid import UUID

from fastapi import APIRouter

from app.api.dependencies.auth import CurrentUser, Db, rate_limit
from app.schemas import advisor as s
from app.services import advisor

router = APIRouter(prefix="/advisor", tags=["advisor"])


@router.get("/recommendations")
def read_inbox(user: CurrentUser, db: Db, dismissed: bool = False) -> s.InsightList:
    return advisor.inbox(db, user, dismissed=dismissed)


@router.post("/analyze", dependencies=[rate_limit("advisor", 20)])
def analyse(user: CurrentUser, db: Db) -> s.AnalysisResponse:
    return advisor.analyse(db, user)


@router.get("/recommendations/{insight_id}")
def read(insight_id: UUID, user: CurrentUser, db: Db) -> s.InsightResponse:
    return advisor.details(db, user, insight_id)


@router.post("/recommendations/{insight_id}/feedback", dependencies=[rate_limit("advisor", 60)])
def give_feedback(insight_id: UUID, data: s.FeedbackRequest, user: CurrentUser, db: Db) -> s.InsightResponse:
    advisor.feedback(db, user, insight_id, data)
    return advisor.details(db, user, insight_id)
