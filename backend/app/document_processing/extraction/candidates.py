"""Turns document text into rule proposals. Everything here is a suggestion for a human editor."""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Literal

from pydantic import TypeAdapter, ValidationError

from app.document_processing.extraction.quotes import quote_found
from app.engines.rules.models import EarnRule, ExclusionRule, FeeRule, RedemptionOption, RewardCap

CandidateType = Literal["EARN_RULE", "EXCLUSION", "CAP", "FEE", "REDEMPTION"]
MODELS: dict[str, TypeAdapter[Any]] = {
    "EARN_RULE": TypeAdapter(EarnRule),
    "EXCLUSION": TypeAdapter(ExclusionRule),
    "CAP": TypeAdapter(RewardCap),
    "FEE": TypeAdapter(FeeRule),
    "REDEMPTION": TypeAdapter(RedemptionOption),
}


@dataclass(frozen=True)
class Candidate:
    candidate_type: CandidateType
    proposed: dict[str, Any]
    quote: str
    page: int
    checks: dict[str, bool] = field(default_factory=dict)
    triage: Literal["GREEN", "AMBER", "RED"] = "RED"


_NUMBER = r"([\d,]+(?:\.\d+)?)"
_RUPEE = r"(?:₹|rs\.?|inr)\s*"


def _number(text: str) -> str:
    return text.replace(",", "").rstrip(".")


def _points(match: re.Match[str], sentence: str) -> dict[str, Any]:
    accelerated = bool(re.search(r"\b(\d+x|bonus|additional|extra|accelerated|partner)\b", sentence, re.I))
    return {
        "rule_key": "bonus_earn" if accelerated else "base_earn",
        "description": f"{_number(match[1])} points per ₹{_number(match[2])}",
        "reward_unit": "POINTS",
        "rate": _number(match[1]),
        "rate_basis_amount": _number(match[2]),
        "rate_semantics": "INCREMENTAL" if accelerated else "TOTAL",
    }


def _cashback(match: re.Match[str], sentence: str) -> dict[str, Any]:
    return {
        "rule_key": f"cashback_{_number(match[1]).replace('.', '_')}_percent",
        "description": f"{_number(match[1])}% cashback",
        "reward_unit": "CASHBACK_INR",
        "rate": _number(match[1]),
        "rate_basis_amount": "100",
        "rounding_method": "PRO_RATA_2DP_DOWN",
    }


def _cap(match: re.Match[str], sentence: str) -> dict[str, Any]:
    period = "STATEMENT_CYCLE" if re.search(r"statement|billing", match[0], re.I) else "CALENDAR_MONTH"
    if re.search(r"quarter", match[0], re.I):
        period = "CALENDAR_QUARTER"
    return {"cap_key": "reward_cap", "cap_amount": _number(match[1]), "period": period}


def _fee(match: re.Match[str], sentence: str) -> dict[str, Any]:
    kind = "JOINING" if "join" in match[0].lower() else "ANNUAL"
    return {"fee_key": f"{kind.lower()}_fee", "fee_type": kind, "amount": _number(match[1])}


def _redemption(match: re.Match[str], sentence: str) -> dict[str, Any]:
    points, rupees = Decimal(_number(match[1])), Decimal(_number(match[2]))
    lowered = sentence.lower()
    channel, label = "STATEMENT_CREDIT", "Statement credit"
    if re.search(r"flight|hotel|travel", lowered):
        channel, label = "TRAVEL_PORTAL", "Flights and hotels"
    elif re.search(r"voucher|catalogue|product", lowered):
        channel, label = "VOUCHER", "Vouchers"
    return {
        "option_key": channel.lower(),
        "label": label,
        "channel": channel,
        "inr_per_point": str((rupees / points).quantize(Decimal("0.000001"))) if points else "0",
        "is_upper_bound": "up to" in lowered,
    }


_EXCLUDED = {"fuel": "FUEL", "rent": "RENT", "wallet": "WALLET_LOAD", "gift card": "GIFT_CARD"}


def _exclusion(match: re.Match[str], sentence: str) -> dict[str, Any]:
    types = [code for word, code in _EXCLUDED.items() if re.search(rf"\b{word}", sentence, re.I)]
    return {
        "rule_key": "excluded_spends",
        "description": "No rewards on " + ", ".join(w for w, c in _EXCLUDED.items() if c in types),
        "conditions": [{"type": "TXN_TYPE_IN", "types": types}] if types else [],
    }


PATTERNS: list[tuple[CandidateType, str, Callable[[re.Match[str], str], dict[str, Any]]]] = [
    ("REDEMPTION", rf"\b{_NUMBER}\s*(?:reward\s+points?|points?|rps?)\s*=\s*{_RUPEE}{_NUMBER}", _redemption),
    (
        "EARN_RULE",
        rf"\b{_NUMBER}\s*(?:bonus\s+|additional\s+|extra\s+)?(?:reward\s+points?|points?|rps?)\s+"
        rf"(?:per|for\s+every|on\s+every|for\s+each)\s+{_RUPEE}{_NUMBER}",
        _points,
    ),
    ("EARN_RULE", rf"\b{_NUMBER}\s*%\s*(?:unlimited\s+)?cash\s?back", _cashback),
    (
        "CAP",
        rf"(?:capped\s+at|maximum\s+(?:of\s+)?|up\s+to)\s*(?:{_RUPEE})?{_NUMBER}\s*(?:reward\s+points?|points?|rps?|cashback)?"
        r"\s*(?:per|every|in\s+a|each)\s+(?:calendar\s+month|month|statement\s+cycle|billing\s+cycle|quarter)",
        _cap,
    ),
    ("FEE", rf"(?:annual|renewal|joining)\s+(?:membership\s+)?fee\s*(?:of|is|:)?\s*{_RUPEE}{_NUMBER}", _fee),
    (
        "EXCLUSION",
        r"\b(?:no\s+(?:reward\s+points?|points?|rewards?|cashback)|not\s+(?:earn|eligible)|excluded|excluding)\b",
        _exclusion,
    ),
]


def _sentences(page: str) -> list[str]:
    flat = re.sub(r"[ \t]+", " ", page)
    parts = re.split(r"(?<=[.;!?])\s+(?=[A-Z0-9•\-])|\n\s*\n|\n(?=\s*(?:[•\-*]|\d+[.)]))", flat)
    return [re.sub(r"\s+", " ", part).strip() for part in parts if part.strip()]


def check(
    candidate_type: CandidateType, proposed: dict[str, Any], quote: str, page: int, pages: Sequence[str]
) -> Candidate:
    """Deterministic checks decide the colour. A proposal cannot vouch for itself."""
    in_document = 1 <= page <= len(pages) and quote_found(quote, pages[page - 1])
    numbers = [proposed.get(k) for k in ("rate", "rate_basis_amount", "cap_amount", "amount")]
    digits = quote.replace(",", "")
    numbers_quoted = all(re.search(rf"(?<!\d){re.escape(str(n))}(?!\d)", digits) for n in numbers if n)
    try:
        MODELS[candidate_type].validate_python(proposed)
        valid = True
    except ValidationError:
        valid = False
    # A percentage is stored per ₹100, which the document does not print.
    if candidate_type == "EARN_RULE" and proposed.get("reward_unit") != "POINTS":
        numbers_quoted = str(proposed.get("rate")) in digits
    checks = {"quote_found": in_document, "numbers_in_quote": numbers_quoted, "schema_valid": valid}
    triage: Literal["GREEN", "AMBER", "RED"] = "GREEN"
    if not in_document or not valid:
        triage = "RED"
    elif not numbers_quoted or candidate_type in ("EXCLUSION", "REDEMPTION"):
        triage = "AMBER"
    return Candidate(candidate_type, proposed, quote, page, checks, triage)


def extract_with_patterns(pages: Sequence[str]) -> list[Candidate]:
    found: list[Candidate] = []
    seen: set[tuple[str, str]] = set()
    for number, page in enumerate(pages, start=1):
        for sentence in _sentences(page):
            if len(sentence) > 600:
                continue
            for candidate_type, pattern, build in PATTERNS:
                match = re.search(pattern, sentence, re.I)
                if not match or (candidate_type, sentence) in seen:
                    continue
                seen.add((candidate_type, sentence))
                found.append(check(candidate_type, build(match, sentence), sentence, number, pages))
    return found[:100]
