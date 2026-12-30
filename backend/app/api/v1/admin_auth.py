from datetime import timedelta

from fastapi import APIRouter, Request, Response

from app.api.dependencies.auth import ADMIN_COOKIE, CurrentAdmin, Db, client_ip, rate_limit, set_cookie
from app.core.config import get_settings
from app.schemas.accounts import AdminResponse, LoginRequest
from app.schemas.base import Message
from app.security.ratelimit import limiter
from app.security.tokens import keyed_hash
from app.services import accounts

router = APIRouter(prefix="/admin/auth", tags=["admin auth"])


@router.post("/login", dependencies=[rate_limit("admin-login", 10, 300)])
def login(data: LoginRequest, request: Request, response: Response, db: Db) -> AdminResponse:
    if get_settings().rate_limit_enabled:
        limiter.check(f"admin-email:{data.email.lower()}", 6, 900)
    admin, token = accounts.admin_login(db, data.email, data.password, keyed_hash(client_ip(request)))
    max_age = int(timedelta(hours=get_settings().admin_session_hours).total_seconds())
    set_cookie(response, ADMIN_COOKIE, token, max_age)
    return AdminResponse.model_validate(admin)


@router.get("/me")
def me(admin: CurrentAdmin) -> AdminResponse:
    return AdminResponse.model_validate(admin)


@router.post("/logout")
def logout(request: Request, response: Response, db: Db) -> Message:
    accounts.end_session(db, request.cookies.get(ADMIN_COOKIE))
    response.delete_cookie(ADMIN_COOKIE, path="/")
    return Message(message="Logged out")
