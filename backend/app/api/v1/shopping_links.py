from fastapi import APIRouter

from app.api.dependencies.auth import CurrentUser, Db, rate_limit
from app.schemas.receipts import ShoppingLinkRequest, ShoppingLinkResponse
from app.services import receipts

router = APIRouter(prefix="/shopping-links", tags=["shopping links"])


@router.post("/parse", dependencies=[rate_limit("links", 60)])
def parse(data: ShoppingLinkRequest, user: CurrentUser, db: Db) -> ShoppingLinkResponse:
    return receipts.read_link(db, data.url)
