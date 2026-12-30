from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import EmailStr, Field, field_validator, model_validator

from app.schemas.base import Quantity, Request, Response, SafeText

Password = Annotated[str, Field(min_length=10, max_length=128)]
ValuationProfile = Literal["CONSERVATIVE", "PRACTICAL", "TRAVEL", "CUSTOM"]


class RegisterRequest(Request):
    display_name: SafeText = Field(min_length=1, max_length=80)
    email: EmailStr
    password: Password
    age_confirmed: bool
    privacy_accepted: bool
    reward_reminders: bool = False

    @field_validator("age_confirmed")
    @classmethod
    def must_be_adult(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must be 18 or older")
        return value

    @field_validator("privacy_accepted")
    @classmethod
    def must_accept(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must accept the privacy notice")
        return value


class LinkResponse(Response):
    message: str
    local_link: str | None = Field(
        default=None, description="Only set outside production when no mail server is configured."
    )


class EmailRequest(Request):
    email: EmailStr


class TokenRequest(Request):
    token: str = Field(min_length=10, max_length=200)


class ResetPasswordRequest(TokenRequest):
    password: Password


class LoginRequest(Request):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordRequest(Request):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: Password


class DeleteAccountRequest(Request):
    password: str = Field(min_length=1, max_length=128)


class UserResponse(Response):
    id: UUID
    email: str
    display_name: str
    onboarded: bool
    valuation_profile: ValuationProfile
    custom_inr_per_point: Quantity | None
    consents: dict[str, bool]
    facts: dict[str, bool]


class UpdateUserRequest(Request):
    display_name: SafeText | None = Field(default=None, min_length=1, max_length=80)
    onboarded: Literal[True] | None = None


class SessionResponse(Response):
    user: UserResponse | None


class PreferencesRequest(Request):
    valuation_profile: ValuationProfile
    custom_inr_per_point: Decimal | None = Field(default=None, ge=Decimal("0.01"), le=10, decimal_places=4)

    @model_validator(mode="after")
    def custom_needs_value(self) -> "PreferencesRequest":
        if self.valuation_profile == "CUSTOM" and self.custom_inr_per_point is None:
            raise ValueError("Enter a value per point")
        return self


class ConsentsRequest(Request):
    REWARD_REMINDERS: bool | None = None
    AI_NARRATION: bool | None = None


class FactsRequest(Request):
    facts: dict[Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]{2,59}$")], bool | None] = Field(max_length=30)


class AdminResponse(Response):
    id: UUID
    email: str
    display_name: str
    roles: list[str]
