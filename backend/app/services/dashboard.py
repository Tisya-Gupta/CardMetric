from sqlalchemy.orm import Session

from app.core.timeutil import today_ist
from app.models import User
from app.repositories import knowledge
from app.schemas.dashboard import DashboardResponse, ToCheck
from app.services import catalogue, purchases, transactions

OPEN_GROUPS = ("NEEDS_ANSWER", "ASK_BANK", "OVERDUE")


def build(db: Session, user: User) -> DashboardResponse:
    cards = catalogue.active_cards(db, user.id)
    verified = knowledge.current_versions(db, [c.card_product_id for c in cards], today_ist())
    groups = [g for g in transactions.audit(db, user, per_group=3).groups if g.key in OPEN_GROUPS]
    return DashboardResponse(
        cards_held=len(cards),
        cards_without_rules=sum(c.card_product_id not in verified for c in cards),
        recent_comparisons=purchases.history(db, user, None, 3).items,
        recent_purchases=transactions.listing(
            db, user, card_id=None, status=None, before=None, limit=3
        ).items,
        to_check=ToCheck(
            count=sum(g.count for g in groups), items=[item for g in groups for item in g.items][:3]
        ),
    )
