from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies.auth import Db
from app.core.errors import Unavailable

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Db) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise Unavailable("Database unavailable") from exc
    return {"status": "ok"}
