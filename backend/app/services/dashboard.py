from sqlalchemy.orm import Session

from app.core.timeutil import today_ist
from app.models import User
from app.repositories import knowledge
from app.schemas.dashboard import DashboardResponse
from app.services import catalogue, purchases


def build(db: Session, user: User) -> DashboardResponse:
    cards = catalogue.active_cards(db, user.id)
    verified = knowledge.current_versions(db, [c.card_product_id for c in cards], today_ist())
    return DashboardResponse(
        cards_held=len(cards),
        cards_without_rules=sum(c.card_product_id not in verified for c in cards),
        recent_comparisons=purchases.history(db, user, None, 3).items,
    )
