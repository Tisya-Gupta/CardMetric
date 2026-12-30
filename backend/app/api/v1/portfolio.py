from fastapi import APIRouter

from app.api.dependencies.auth import CurrentUser, Db, rate_limit
from app.schemas import portfolio as s
from app.services import insights, spending

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.get("/insights", dependencies=[rate_limit("insights", 60)])
def read_insights(user: CurrentUser, db: Db, months: s.Months = 6) -> s.InsightsResponse:
    return insights.insights(db, user, months)


@router.get("/spending-analysis", dependencies=[rate_limit("insights", 60)])
def read_spending(user: CurrentUser, db: Db, months: s.Months = 6) -> s.SpendingAnalysisResponse:
    return insights.spending_analysis(db, user, months)


@router.get("/spend-profile")
def read_profile(user: CurrentUser, db: Db) -> s.SpendProfileResponse:
    return spending.describe_profile(db, user)


@router.put("/spend-profile", dependencies=[rate_limit("profile", 60)])
def save_profile(data: s.SpendProfileRequest, user: CurrentUser, db: Db) -> s.SpendProfileResponse:
    spending.save_profile(db, user, data)
    return spending.describe_profile(db, user)
