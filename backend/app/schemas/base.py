from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, PlainSerializer

from app.core.money import plain, q2
from app.security.sensitive import reject_card_numbers


class Request(BaseModel):
    """Request bodies reject unknown fields, so typos never pass silently."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)


Money = Annotated[Decimal, PlainSerializer(lambda v: format(q2(v), "f"), return_type=str)]
Quantity = Annotated[Decimal, PlainSerializer(plain, return_type=str)]
AmountIn = Annotated[Decimal, Field(ge=1, le=10_000_000, max_digits=10, decimal_places=2)]
SafeText = Annotated[str, AfterValidator(reject_card_numbers)]


class Message(Response):
    message: str
