"""What we can tell from purchases the user recorded: how much of a limit is used, which offers are used."""

from collections.abc import Sequence
from datetime import date

from sqlalchemy.orm import Session

from app.engines.purchase.models import CapUsage, Offer
from app.engines.rules.models import RuleSet
from app.models import UserCard


def cap_usage(db: Session, card: UserCard, rules: RuleSet, day: date) -> dict[str, CapUsage]:
    return {}


def used_offers(db: Session, cards: Sequence[UserCard], offers: Sequence[Offer]) -> dict[str, bool]:
    return {}
