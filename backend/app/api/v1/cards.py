from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response
from sqlalchemy import select

from app.api.dependencies.auth import CurrentUser, Db
from app.core.errors import NotFound
from app.models import CardIssuer
from app.schemas.cards import (
    AddCardRequest,
    CardDetails,
    CardTerms,
    CatalogueResponse,
    IssuerResponse,
    RedemptionTerm,
    UpdateCardRequest,
    UserCardResponse,
)
from app.services import catalogue

router = APIRouter(prefix="/cards", tags=["cards"])


@router.get("/catalog")
def search_catalog(
    user: CurrentUser,
    db: Db,
    q: Annotated[str, Query(max_length=80)] = "",
    issuer: Annotated[str | None, Query(max_length=30)] = None,
) -> CatalogueResponse:
    issuers = db.scalars(select(CardIssuer).order_by(CardIssuer.name))
    return CatalogueResponse(
        items=catalogue.search(db, user, q, issuer),
        issuers=[IssuerResponse.model_validate(i) for i in issuers],
    )


@router.get("/catalog/{slug}")
def catalog_card(slug: str, user: CurrentUser, db: Db) -> CardDetails:
    return catalogue.details(db, user, slug)


@router.get("")
def list_cards(user: CurrentUser, db: Db) -> list[UserCardResponse]:
    return catalogue.to_user_cards(db, catalogue.active_cards(db, user.id))


@router.post("", status_code=201)
def add_card(data: AddCardRequest, user: CurrentUser, db: Db) -> UserCardResponse:
    return catalogue.to_user_cards(db, [catalogue.add_card(db, user, data)])[0]


@router.get("/{card_id}/details")
def card_details(card_id: UUID, user: CurrentUser, db: Db) -> CardDetails:
    return catalogue.details(db, user, catalogue.held_card(db, user.id, card_id).card_product.slug)


@router.get("/{card_id}/rules")
def card_rules(card_id: UUID, user: CurrentUser, db: Db) -> CardTerms:
    """The verified terms that apply today. 404 when nobody has verified this card yet."""
    details = catalogue.details(db, user, catalogue.held_card(db, user.id, card_id).card_product.slug)
    if details.terms is None:
        raise NotFound("This card has no verified terms yet")
    return details.terms


@router.get("/{card_id}/redemption-options")
def redemption_options(card_id: UUID, user: CurrentUser, db: Db) -> list[RedemptionTerm]:
    return card_rules(card_id, user, db).redemptions


@router.patch("/{card_id}")
def update_card(card_id: UUID, data: UpdateCardRequest, user: CurrentUser, db: Db) -> UserCardResponse:
    card = catalogue.held_card(db, user.id, card_id)
    for name, value in data.model_dump(exclude_unset=True).items():
        setattr(card, name, value)
    db.commit()
    return catalogue.to_user_cards(db, [card])[0]


@router.delete("/{card_id}", status_code=204)
def remove_card(card_id: UUID, user: CurrentUser, db: Db) -> Response:
    catalogue.remove_card(db, user, card_id)
    return Response(status_code=204)
