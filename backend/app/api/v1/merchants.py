from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies.auth import CurrentUser, Db
from app.repositories import merchants
from app.schemas.merchants import CategoryResponse, MerchantResponse

router = APIRouter(tags=["merchants"])


@router.get("/merchants")
def search_merchants(
    user: CurrentUser, db: Db, q: Annotated[str, Query(max_length=80)] = ""
) -> list[MerchantResponse]:
    return [MerchantResponse.model_validate(m) for m in merchants.search(db, q)]


@router.get("/categories")
def list_categories(user: CurrentUser, db: Db) -> list[CategoryResponse]:
    return [CategoryResponse.model_validate(c) for c in merchants.categories(db)]
