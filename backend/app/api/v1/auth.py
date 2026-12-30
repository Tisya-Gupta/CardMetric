from datetime import timedelta

from fastapi import APIRouter, Request, Response

from app.api.dependencies.auth import USER_COOKIE, Db, rate_limit, set_cookie
from app.core.config import get_settings
from app.models import User
from app.schemas.accounts import (
    EmailRequest,
    LinkResponse,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionResponse,
    TokenRequest,
    UserResponse,
)
from app.schemas.base import Message
from app.security.ratelimit import limiter
from app.services import accounts

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=202, dependencies=[rate_limit("register", 10, 600)])
def register(data: RegisterRequest, db: Db) -> LinkResponse:
    link = accounts.register(db, data)
    return LinkResponse(message="Check your email for a confirmation link", local_link=link)


@router.post("/verify-email", dependencies=[rate_limit("verify", 20)])
def verify_email(data: TokenRequest, db: Db) -> Message:
    accounts.verify_email(db, data.token)
    return Message(message="Email confirmed")


@router.post("/resend-verification", status_code=202, dependencies=[rate_limit("resend", 5, 600)])
def resend_verification(data: EmailRequest, db: Db) -> LinkResponse:
    link = accounts.request_link(db, data.email, "VERIFY_EMAIL")
    return LinkResponse(message="If this address needs confirming, a new link is on its way", local_link=link)


@router.post("/forgot-password", status_code=202, dependencies=[rate_limit("forgot", 5, 600)])
def forgot_password(data: EmailRequest, db: Db) -> LinkResponse:
    link = accounts.request_link(db, data.email, "RESET_PASSWORD")
    return LinkResponse(message="If an account exists, a reset link is on its way", local_link=link)


@router.post("/reset-password", dependencies=[rate_limit("reset", 10, 600)])
def reset_password(data: ResetPasswordRequest, db: Db) -> Message:
    accounts.reset_password(db, data.token, data.password)
    return Message(message="Password changed. Please log in")


@router.post("/login", dependencies=[rate_limit("login", 20, 300)])
def login(data: LoginRequest, response: Response, db: Db) -> UserResponse:
    if get_settings().rate_limit_enabled:
        limiter.check(f"login-email:{data.email.lower()}", 10, 900)
    user, token = accounts.login(db, data.email, data.password)
    max_age = int(timedelta(days=get_settings().user_session_days).total_seconds())
    set_cookie(response, USER_COOKIE, token, max_age)
    return accounts.describe_user(db, user)


@router.get("/session")
def session(request: Request, db: Db) -> SessionResponse:
    """Who is signed in, for pages that visitors can open too. Being signed out is not an error here."""
    found = accounts.find_session(db, request.cookies.get(USER_COOKIE))
    user = db.get(User, found.user_id) if found and found.user_id else None
    return SessionResponse(user=accounts.describe_user(db, user) if user else None)


@router.post("/logout")
def logout(request: Request, response: Response, db: Db) -> Message:
    accounts.end_session(db, request.cookies.get(USER_COOKIE))
    response.delete_cookie(USER_COOKIE, path="/")
    return Message(message="Logged out")
