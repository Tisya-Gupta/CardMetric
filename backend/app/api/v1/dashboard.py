from fastapi import APIRouter

from app.api.dependencies.auth import CurrentUser, Db
from app.schemas.dashboard import DashboardResponse
from app.services import dashboard

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
def read_dashboard(user: CurrentUser, db: Db) -> DashboardResponse:
    return dashboard.build(db, user)
