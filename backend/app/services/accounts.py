from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import DomainError, Forbidden, Unauthenticated, ValidationFailed
from app.core.timeutil import utc_now
from app.integrations.mailer import send_mail
from app.integrations.storage import get_storage
from app.models import AccountToken, AdminUser, AuthSession, Receipt, User, UserConsent, UserFact
from app.schemas.accounts import RegisterRequest, UserResponse
from app.security import passwords
from app.security.tokens import hash_token, new_token
from app.services import audit

NOTICE_VERSION = "2026-12-30"
LINK_LIFETIME = {"VERIFY_EMAIL": timedelta(hours=24), "RESET_PASSWORD": timedelta(hours=1)}


class EmailNotVerified(Forbidden):
    code = "EMAIL_NOT_VERIFIED"
    title = "Confirm your email address first"


class InvalidLink(DomainError):
    status = 400
    code = "INVALID_LINK"
    title = "This link has expired or was already used"


def find_user(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def _check_password_rules(password: str, field: str = "password") -> None:
    if passwords.is_common(password):
        raise ValidationFailed(errors=[{"field": field, "message": "Choose a less common password"}])


def _issue_link(db: Session, user: User, purpose: str) -> str:
    token = new_token()
    db.execute(
        update(AccountToken)
        .where(
            AccountToken.user_id == user.id, AccountToken.purpose == purpose, AccountToken.used_at.is_(None)
        )
        .values(used_at=func.now())
    )
    expires = utc_now() + LINK_LIFETIME[purpose]
    db.add(AccountToken(user_id=user.id, purpose=purpose, token_hash=hash_token(token), expires_at=expires))
    path = "verify-email" if purpose == "VERIFY_EMAIL" else "reset-password"
    return f"{get_settings().public_web_url}/{path}?token={token}"


def _deliver_link(user: User, purpose: str, link: str) -> str | None:
    """Emails the link. Outside production without a mail server, returns it so the screen can show it."""
    if purpose == "VERIFY_EMAIL":
        subject, body = (
            "Confirm your CardMetric email",
            f"Confirm your email address:\n\n{link}\n\nValid for 24 hours.",
        )
    else:
        subject, body = (
            "Reset your CardMetric password",
            f"Choose a new password:\n\n{link}\n\nValid for 1 hour.",
        )
    send_mail(user.email, subject, body)
    settings = get_settings()
    return link if not settings.is_production and not settings.mail_configured else None


def register(db: Session, data: RegisterRequest) -> str | None:
    """Creates an unverified account. Behaves the same for an existing address to avoid disclosing accounts."""
    _check_password_rules(data.password)
    password_hash = passwords.hash_password(data.password)
    if find_user(db, data.email):
        return None
    user = User(email=data.email, display_name=data.display_name, password_hash=password_hash)
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return None
    set_consent(db, user.id, "CORE_SERVICE", True)
    set_consent(db, user.id, "REWARD_REMINDERS", data.reward_reminders)
    set_consent(db, user.id, "AI_NARRATION", False)
    audit.record(db, action="USER.REGISTER", entity_type="user", entity_id=user.id, actor_type="USER")
    link = _issue_link(db, user, "VERIFY_EMAIL")
    db.commit()
    return _deliver_link(user, "VERIFY_EMAIL", link)


def request_link(db: Session, email: str, purpose: str) -> str | None:
    user = find_user(db, email)
    if user is None or (purpose == "VERIFY_EMAIL" and user.email_verified_at is not None):
        return None
    link = _issue_link(db, user, purpose)
    db.commit()
    return _deliver_link(user, purpose, link)


def _consume_link(db: Session, token: str, purpose: str) -> User:
    row = db.scalar(
        select(AccountToken)
        .where(AccountToken.token_hash == hash_token(token), AccountToken.purpose == purpose)
        .with_for_update()
    )
    if row is None or row.used_at is not None or row.expires_at <= utc_now():
        raise InvalidLink()
    row.used_at = utc_now()
    return db.get_one(User, row.user_id)


def verify_email(db: Session, token: str) -> None:
    user = _consume_link(db, token, "VERIFY_EMAIL")
    user.email_verified_at = utc_now()
    db.commit()


def reset_password(db: Session, token: str, password: str) -> None:
    _check_password_rules(password)
    user = _consume_link(db, token, "RESET_PASSWORD")
    user.password_hash = passwords.hash_password(password)
    user.email_verified_at = user.email_verified_at or utc_now()
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    audit.record(db, action="USER.PASSWORD_RESET", entity_type="user", entity_id=user.id, actor_type="USER")
    db.commit()


def change_password(db: Session, user: User, current: str, new: str, keep_session: UUID) -> None:
    if not passwords.verify_password(current, user.password_hash):
        raise ValidationFailed(
            errors=[{"field": "current_password", "message": "This password is incorrect"}]
        )
    _check_password_rules(new, "new_password")
    user.password_hash = passwords.hash_password(new)
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.id != keep_session))
    audit.record(db, action="USER.PASSWORD_CHANGE", entity_type="user", entity_id=user.id, actor_type="USER")
    db.commit()


def _start_session(
    db: Session, *, expires_at: datetime, user_id: UUID | None = None, admin_id: UUID | None = None
) -> str:
    token = new_token()
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= utc_now()))
    db.add(
        AuthSession(
            token_hash=hash_token(token), user_id=user_id, admin_user_id=admin_id, expires_at=expires_at
        )
    )
    return token


def login(db: Session, email: str, password: str) -> tuple[User, str]:
    user = find_user(db, email)
    if not passwords.verify_password(password, user.password_hash if user else None) or user is None:
        raise Unauthenticated("Email or password is incorrect", code="INVALID_CREDENTIALS")
    if user.email_verified_at is None:
        raise EmailNotVerified()
    token = _start_session(
        db, expires_at=utc_now() + timedelta(days=get_settings().user_session_days), user_id=user.id
    )
    db.commit()
    return user, token


def admin_login(db: Session, email: str, password: str, ip_hash: str | None) -> tuple[AdminUser, str]:
    admin = db.scalar(select(AdminUser).where(AdminUser.email == email))
    valid = passwords.verify_password(password, admin.password_hash if admin else None)
    if admin is None or not valid or not admin.is_active:
        raise Unauthenticated("Email or password is incorrect", code="INVALID_CREDENTIALS")
    token = _start_session(
        db, expires_at=utc_now() + timedelta(hours=get_settings().admin_session_hours), admin_id=admin.id
    )
    audit.record(
        db, action="ADMIN.LOGIN", entity_type="admin_user", entity_id=admin.id, actor_type="ADMIN",
        actor_id=admin.id, ip_hash=ip_hash,
    )  # fmt: skip
    db.commit()
    return admin, token


def find_session(db: Session, token: str | None) -> AuthSession | None:
    if not token:
        return None
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
    return session if session and session.expires_at > utc_now() else None


def end_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(delete(AuthSession).where(AuthSession.token_hash == hash_token(token)))
        db.commit()


def set_consent(db: Session, user_id: UUID, purpose: str, granted: bool) -> None:
    action = "GRANTED" if granted else "WITHDRAWN"
    db.add(UserConsent(user_id=user_id, purpose=purpose, action=action, notice_version=NOTICE_VERSION))


def current_consents(db: Session, user_id: UUID) -> dict[str, bool]:
    rows = db.scalars(
        select(UserConsent)
        .ext(distinct_on(UserConsent.purpose))
        .where(UserConsent.user_id == user_id)
        .order_by(UserConsent.purpose, UserConsent.recorded_at.desc(), UserConsent.id.desc())
    )
    return {row.purpose: row.action == "GRANTED" for row in rows}


def user_facts(db: Session, user_id: UUID) -> dict[str, bool]:
    return {f.fact_key: f.value for f in db.scalars(select(UserFact).where(UserFact.user_id == user_id))}


def set_fact(db: Session, user_id: UUID, key: str, value: bool | None) -> None:
    fact = db.get(UserFact, (user_id, key))
    if value is None:
        if fact:
            db.delete(fact)
    elif fact:
        fact.value = value
    else:
        db.add(UserFact(user_id=user_id, fact_key=key, value=value))


def delete_account(db: Session, user: User, password: str) -> None:
    """Hard delete. Every user-owned table cascades from users."""
    if not passwords.verify_password(password, user.password_hash):
        raise ValidationFailed(errors=[{"field": "password", "message": "This password is incorrect"}])
    user_id = user.id
    files = db.scalars(select(Receipt.storage_key).where(Receipt.user_id == user_id)).all()
    db.execute(delete(User).where(User.id == user_id))
    audit.record(db, action="USER.DELETE", entity_type="user", entity_id=user_id)
    db.commit()
    for key in files:
        get_storage().delete(key)


def describe_user(db: Session, user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        onboarded=user.onboarded_at is not None,
        valuation_profile=user.valuation_profile,
        custom_inr_per_point=user.custom_inr_per_point,
        consents=current_consents(db, user.id),
        facts=user_facts(db, user.id),
    )
