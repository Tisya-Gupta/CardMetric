from fastapi import APIRouter

from app.api.v1 import (
    admin_auth,
    admin_catalogue,
    admin_offers,
    admin_sources,
    advisor,
    auth,
    cards,
    dashboard,
    health,
    merchants,
    portfolio,
    purchases,
    receipts,
    reconciliations,
    rewards,
    shopping_links,
    transactions,
    users,
)

api_router = APIRouter(prefix="/api/v1")
for module in (
    health, auth, users, cards, merchants, purchases, rewards, transactions, reconciliations,
    receipts, shopping_links,
    portfolio, advisor, dashboard,
    admin_auth, admin_catalogue, admin_offers, admin_sources,
):  # fmt: skip
    api_router.include_router(module.router)
