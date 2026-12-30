"""The spending that insights and advice are based on: recorded purchases plus declared monthly amounts."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import field_error
from app.core.money import ZERO
from app.core.timeutil import today_ist
from app.engines.portfolio.engine import sufficiency
from app.engines.portfolio.models import Spend, Sufficiency
from app.engines.portfolio.typical import TYPICAL
from app.engines.purchase.models import MccEvidence
from app.engines.reconciliation.reconcile import confirmed_mcc
from app.models import Merchant, SpendCategory, SpendProfile, Transaction, User
from app.schemas import portfolio as s
from app.services import engine_inputs
from app.services.verification import refunded_amount

GROUP_LABELS = {
    "ONLINE_SHOPPING": "Online shopping",
    "OFFLINE_SHOPPING": "Offline shopping",
    "DINING": "Dining",
    "TRAVEL": "Travel",
    "ENTERTAINMENT": "Entertainment",
    "OTHER": "Other",
}


@dataclass(frozen=True)
class Basis:
    first: date
    last: date
    months: int
    recorded: list[tuple[Transaction, Spend]]
    declared: list[Spend]
    profile: Mapping[str, Decimal]

    @property
    def spends(self) -> list[Spend]:
        """In calendar order, recorded purchases before the estimate of the same month."""
        return sorted([spend for _, spend in self.recorded] + self.declared, key=lambda item: item.month)

    @property
    def sufficiency(self) -> Sufficiency:
        return sufficiency(len(self.recorded), bool(self.profile))


def categories(db: Session) -> dict[str, SpendCategory]:
    return {c.key: c for c in db.scalars(select(SpendCategory).order_by(SpendCategory.position))}


def profile_of(db: Session, user: User) -> dict[str, Decimal]:
    rows = db.scalars(
        select(SpendProfile).where(SpendProfile.user_id == user.id).order_by(SpendProfile.category)
    )
    return {row.category: row.monthly_amount for row in rows}


def describe_profile(db: Session, user: User) -> s.SpendProfileResponse:
    amounts = profile_of(db, user)
    return s.SpendProfileResponse(
        categories=[
            s.ProfileCategory(
                category=c.key, label=c.label, group=c.portfolio_group,
                group_label=GROUP_LABELS[c.portfolio_group], monthly_amount=amounts.get(c.key),
            )
            for c in categories(db).values()
        ],
        total=sum(amounts.values(), ZERO),
    )  # fmt: skip


def save_profile(db: Session, user: User, data: s.SpendProfileRequest) -> None:
    known = categories(db)
    if unknown := next((key for key in data.amounts if key not in known), None):
        raise field_error(f"amounts.{unknown}", "Choose a category from the list")
    # Two saves at the same moment would otherwise insert the same rows.
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    db.execute(delete(SpendProfile).where(SpendProfile.user_id == user.id))
    db.expire_all()
    for key, amount in data.amounts.items():
        if amount > 0:
            db.add(SpendProfile(user_id=user.id, category=key, monthly_amount=amount))
    db.commit()


def _month(day: date) -> int:
    return day.year * 12 + day.month - 1


def basis(db: Session, user: User, months: int) -> Basis:
    """Refunded amounts do not count. Declared spending only fills what was not recorded, month by month."""
    today = today_ist()
    start = _month(today) - months + 1
    first = date(start // 12, start % 12 + 1, 1)
    known = categories(db)
    rows = db.scalars(
        select(Transaction)
        .where(Transaction.user_id == user.id, Transaction.transaction_date.between(first, today))
        .order_by(Transaction.transaction_date, Transaction.id)
        .options(selectinload(Transaction.adjustments))
    ).all()
    merchant_ids = {row.merchant_id for row in rows if row.merchant_id}
    shops = {m.id: m for m in db.scalars(select(Merchant).where(Merchant.id.in_(merchant_ids)))}

    recorded = []
    spent: dict[tuple[int, str], Decimal] = defaultdict(lambda: ZERO)
    for row in rows:
        amount = row.amount_charged - refunded_amount(row)
        if amount <= 0:
            continue
        shop = shops.get(row.merchant_id) if row.merchant_id else None
        month = _month(row.transaction_date)
        spent[month, row.category] += amount
        codes = confirmed_mcc(row.reported_mcc) if row.reported_mcc else engine_inputs.evidence_of(shop)
        spend = Spend.model_validate(
            {
                "category": row.category, "txn_type": known[row.category].txn_type, "amount": amount,
                "month": month, "channel": row.channel, "merchant_slug": shop.slug if shop else None,
                "mccs": codes, "payment_mode": row.payment_mode, "emi_months": row.emi_months,
                "day": row.transaction_date,
            }
        )  # fmt: skip
        recorded.append((row, spend))

    profile = profile_of(db, user)
    declared = []
    for month in range(start, start + months):
        for key, monthly in profile.items():
            missing = monthly - spent[month, key]
            if missing <= 0:
                continue
            code, channel = TYPICAL.get(key, TYPICAL["OTHER"])
            declared.append(
                Spend.model_validate(
                    {
                        "category": key, "txn_type": known[key].txn_type, "amount": missing, "month": month,
                        "channel": channel, "mccs": (MccEvidence(mcc=code, confidence="LIKELY"),),
                    }
                )
            )  # fmt: skip
    return Basis(first, today, months, recorded, declared, profile)


def describe_basis(data: Basis) -> s.Basis:
    count = len(data.recorded)
    purchases = f"{count} purchase{'' if count == 1 else 's'} you recorded"
    if data.profile and count:
        source = f"{purchases} and the monthly spending you entered"
    elif data.profile:
        source = "the monthly spending you entered"
    else:
        source = purchases
    return s.Basis(
        from_date=data.first, to_date=data.last, months=data.months, recorded_purchases=count,
        recorded_amount=sum((spend.amount for _, spend in data.recorded), ZERO),
        declared_amount=sum((spend.amount for spend in data.declared), ZERO),
        sufficiency=data.sufficiency,
        notice=f"Based on {source}. This is not your complete spending.",
    )  # fmt: skip
