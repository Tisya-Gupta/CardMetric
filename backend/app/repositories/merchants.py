from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Merchant, MerchantAlias, SpendCategory


def search(db: Session, text: str, limit: int = 20) -> Sequence[Merchant]:
    query = select(Merchant)
    if text := text.strip().lower():
        pattern = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        aliases = select(MerchantAlias.merchant_id).where(MerchantAlias.alias.ilike(pattern))
        query = query.where(or_(Merchant.name.ilike(pattern), Merchant.id.in_(aliases)))
    return db.scalars(query.order_by(Merchant.is_demo.desc(), Merchant.name).limit(limit)).all()


def by_slug(db: Session, slug: str) -> Merchant | None:
    return db.scalar(select(Merchant).where(Merchant.slug == slug))


def by_name(db: Session, name: str) -> Merchant | None:
    """A typed name that is exactly a known shop or one of its aliases."""
    name = name.strip().lower()
    aliases = select(MerchantAlias.merchant_id).where(func.lower(MerchantAlias.alias) == name)
    return db.scalar(
        select(Merchant).where(or_(func.lower(Merchant.name) == name, Merchant.id.in_(aliases))).limit(1)
    )


def categories(db: Session) -> Sequence[SpendCategory]:
    return db.scalars(select(SpendCategory).order_by(SpendCategory.position)).all()
