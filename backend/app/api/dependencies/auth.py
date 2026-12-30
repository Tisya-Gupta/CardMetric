from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import Forbidden, Unauthenticated
from app.models import AdminUser, AuthSession, User
from app.security.ratelimit import limiter
from app.services import accounts

USER_COOKIE = "cm_session"
ADMIN_COOKIE = "cm_admin_session"

Db = Annotated[Session, Depends(get_db)]


def client_ip(request: Request) -> str:
    """The last forwarded address is the one our own proxy added; earlier ones can be forged."""
    if get_settings().trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def rate_limit(bucket: str, limit: int, window_seconds: int = 60):
    def dependency(request: Request) -> None:
        if get_settings().rate_limit_enabled:
            limiter.check(f"{bucket}:{client_ip(request)}", limit, window_seconds)

    return Depends(dependency)


def set_cookie(response: Response, name: str, token: str, max_age: int) -> None:
    response.set_cookie(
        name, token, max_age=max_age, httponly=True, samesite="lax", path="/",
        secure=get_settings().is_production,
    )  # fmt: skip


def current_session(request: Request, db: Db) -> AuthSession:
    session = accounts.find_session(db, request.cookies.get(USER_COOKIE))
    if session is None or session.user_id is None:
        raise Unauthenticated()
    return session


def current_user(db: Db, session: Annotated[AuthSession, Depends(current_session)]) -> User:
    user = db.get(User, session.user_id)
    if user is None:
        raise Unauthenticated()
    return user


def current_admin(request: Request, db: Db) -> AdminUser:
    session = accounts.find_session(db, request.cookies.get(ADMIN_COOKIE))
    admin = db.get(AdminUser, session.admin_user_id) if session and session.admin_user_id else None
    if admin is None or not admin.is_active:
        raise Unauthenticated()
    return admin


def _with_role(role: str):
    def dependency(admin: Annotated[AdminUser, Depends(current_admin)]) -> AdminUser:
        if role not in admin.roles and "SUPERADMIN" not in admin.roles:
            raise Forbidden()
        return admin

    return dependency


CurrentUser = Annotated[User, Depends(current_user)]
CurrentSession = Annotated[AuthSession, Depends(current_session)]
CurrentAdmin = Annotated[AdminUser, Depends(current_admin)]
Editor = Annotated[AdminUser, Depends(_with_role("EDITOR"))]
Reviewer = Annotated[AdminUser, Depends(_with_role("REVIEWER"))]
