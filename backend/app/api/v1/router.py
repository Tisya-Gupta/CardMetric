from fastapi import APIRouter

from app.api.v1 import admin_auth, admin_catalogue, admin_sources, auth, cards, health, merchants, users

api_router = APIRouter(prefix="/api/v1")
for module in (health, auth, users, cards, merchants, admin_auth, admin_catalogue, admin_sources):
    api_router.include_router(module.router)
