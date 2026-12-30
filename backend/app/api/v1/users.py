from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse

from app.api.dependencies.auth import USER_COOKIE, CurrentSession, CurrentUser, Db, rate_limit
from app.core.timeutil import utc_now
from app.schemas.accounts import (
    ChangePasswordRequest,
    ConsentsRequest,
    DeleteAccountRequest,
    FactsRequest,
    PreferencesRequest,
    UpdateUserRequest,
    UserResponse,
)
from app.schemas.base import Message
from app.services import accounts, export

router = APIRouter(prefix="/users/me", tags=["users"])


@router.get("")
def read_me(user: CurrentUser, db: Db) -> UserResponse:
    return accounts.describe_user(db, user)


@router.patch("")
def update_me(data: UpdateUserRequest, user: CurrentUser, db: Db) -> UserResponse:
    if data.display_name:
        user.display_name = data.display_name
    if data.onboarded and user.onboarded_at is None:
        user.onboarded_at = utc_now()
    db.commit()
    return accounts.describe_user(db, user)


@router.put("/preferences")
def update_preferences(data: PreferencesRequest, user: CurrentUser, db: Db) -> UserResponse:
    user.valuation_profile = data.valuation_profile
    user.custom_inr_per_point = data.custom_inr_per_point if data.valuation_profile == "CUSTOM" else None
    db.commit()
    return accounts.describe_user(db, user)


@router.put("/consents")
def update_consents(data: ConsentsRequest, user: CurrentUser, db: Db) -> UserResponse:
    current = accounts.current_consents(db, user.id)
    for purpose, granted in data.model_dump(exclude_none=True).items():
        if current.get(purpose) != granted:
            accounts.set_consent(db, user.id, purpose, granted)
    db.commit()
    return accounts.describe_user(db, user)


@router.put("/facts")
def update_facts(data: FactsRequest, user: CurrentUser, db: Db) -> UserResponse:
    for key, value in data.facts.items():
        accounts.set_fact(db, user.id, key, value)
    db.commit()
    return accounts.describe_user(db, user)


@router.get("/export", dependencies=[rate_limit("export", 10, 600)])
def export_me(user: CurrentUser, db: Db) -> JSONResponse:
    """Everything stored about the user, as a file."""
    headers = {"Content-Disposition": 'attachment; filename="cardmetric-data.json"'}
    return JSONResponse(export.export(db, user), headers=headers)


@router.post("/password", dependencies=[rate_limit("password", 10, 600)])
def change_password(
    data: ChangePasswordRequest, user: CurrentUser, session: CurrentSession, db: Db
) -> Message:
    accounts.change_password(db, user, data.current_password, data.new_password, session.id)
    return Message(message="Password changed")


@router.post("/deletion", dependencies=[rate_limit("deletion", 10, 600)])
def delete_me(data: DeleteAccountRequest, response: Response, user: CurrentUser, db: Db) -> Message:
    accounts.delete_account(db, user, data.password)
    response.delete_cookie(USER_COOKIE, path="/")
    return Message(message="Your account was deleted")
