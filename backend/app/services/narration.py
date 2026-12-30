"""Optional rewording of an explanation. The text may only repeat numbers that the engine produced."""

import re
from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.core.errors import Forbidden, Unavailable
from app.integrations.llm import get_language_model
from app.models import User
from app.services import accounts

MAX_LENGTH = 700
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_FORBIDDEN = re.compile(
    r"\b(guarantee\w*|definitely|certainly|risk[- ]free|hundreds?|thousands?|lakhs?|crores?|percent|"
    r"half|double|twice|triple)\b|%",
    re.IGNORECASE,
)
SYSTEM = (
    "Rewrite the sentences for a person who knows nothing about credit cards. Use short, simple English. "
    "Keep every number exactly as written and add no other number, fact, advice or promise. "
    'Answer with JSON: {"text": "..."}'
)


def is_allowed(db: Session, user: User) -> bool:
    return get_language_model() is not None and accounts.current_consents(db, user.id).get(
        "AI_NARRATION", False
    )


def is_faithful(text: str, source: str) -> bool:
    allowed = set(_NUMBER.findall(source))
    invented = [n for n in _NUMBER.findall(text) if n not in allowed]
    new_claims = [m.group() for m in _FORBIDDEN.finditer(text) if m.group().lower() not in source.lower()]
    return 0 < len(text) <= MAX_LENGTH and not invented and not new_claims


def reword(db: Session, user: User, sentences: Sequence[str]) -> str:
    if not is_allowed(db, user):
        raise Forbidden("Allow simpler wording in Settings first", code="CONSENT_REQUIRED")
    model = get_language_model()
    source = " ".join(sentences)
    answer = model.complete_json(SYSTEM, source) if model else None
    text = answer.get("text") if isinstance(answer, dict) else None
    if not isinstance(text, str) or not is_faithful(text.strip(), source):
        raise Unavailable("No reliable rewording is available right now. The calculation is unchanged")
    return text.strip()
