"""Suggests shop, amount, date and product from the text of a receipt. Never which card was used."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.security.sensitive import contains_card_number

_CURRENCY = re.compile(r"(₹|(?<![a-z])(?:rs|inr)(?![a-z])\.?)", re.I)
# "Total3,200.00": text recognition lost the gap. Only figures written like money are separated.
_GLUED = re.compile(r"(?<=[A-Za-z])(?=(?:\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d+\.\d{2})(?![A-Za-z\d:%/]))")
# Not part of a word, date, time or code. Text recognition sometimes glues a stray digit to a word.
_AMOUNT = re.compile(
    r"(?<![A-Za-z\d.,/])(?<!\d[:-])(\d{1,3}(?:,\d{2,3})+|\d+)(\.\d{1,2})?(?![A-Za-z\d:%]|[.,/-]\d)"
)
_TOTALS = (
    re.compile(r"(grand\s*total|amount\s*paid|total\s*paid|paid\s*amount)(?![a-z])", re.I),
    re.compile(
        r"(net\s*(payable|amount|total)|amount\s*payable|total\s*payable|bill\s*(total|amount)"
        r"|invoice\s*(total|value)|order\s*total|total\s*amount)(?![a-z])",
        re.I,
    ),
    re.compile(r"(?<![a-z])total(?![a-z])", re.I),
)
_NOT_A_TOTAL = re.compile(
    r"sub\s*-?\s*total|total\s*(items?|qty|quantity|savings?|discount|tax|gst|cgst|sgst|points?)|saved|taxable",
    re.I,
)
_MONTHS = {name: i for i, name in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), start=1
)}  # fmt: skip
_DAY_FIRST = re.compile(r"(?<!\d)(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})(?!\d)")
_YEAR_FIRST = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
_DAY_MONTH = re.compile(
    r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?[\s\-]*([A-Za-z]{3})[a-z]*[\s\-,.']*(\d{4}|\d{2})(?!\d)"
)
_MONTH_DAY = re.compile(r"\b([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})(?!\d)")
_HEADING = re.compile(
    r"invoice|receipt|cash\s*memo|gstin|original|duplicate|\bbill\b|welcome|thank|www\.|@|phone|tel\b|mob|date|order",
    re.I,
)
_ITEMS = re.compile(r"\b(item|description|particulars|product)s?\b", re.I)
_MASKED = re.compile(r"(?:[xX*•#]{2,}[\s-]*)+\d{2,4}\b")
_LONG_NUMBER = re.compile(r"(?:\d[ -]?){13,19}")
HIDDEN = "[number hidden]"
OLDEST = timedelta(days=730)


@dataclass(frozen=True)
class Suggestion:
    merchant_name: str | None = None
    merchant_slug: str | None = None
    amount: Decimal | None = None
    purchase_date: date | None = None
    product: str | None = None


def hide_card_numbers(line: str) -> str:
    """Receipts often print part of a card number. We do not keep it."""
    line = _MASKED.sub(HIDDEN, line)
    return _LONG_NUMBER.sub(lambda m: HIDDEN if contains_card_number(m.group()) else m.group(), line)


def _amounts(line: str) -> list[Decimal]:
    text = _GLUED.sub(" ", _CURRENCY.sub(" ", line))
    return [Decimal(m[1].replace(",", "") + (m[2] or "")) for m in _AMOUNT.finditer(text)]


def find_amount(lines: Sequence[str]) -> Decimal | None:
    """Only a figure that the receipt itself calls a total. We do not guess from the largest number."""
    for pattern in _TOTALS:
        for index in range(len(lines) - 1, -1, -1):
            line = lines[index]
            label = pattern.search(line)
            if label is None or _NOT_A_TOTAL.search(line):
                continue
            found = _amounts(line[label.start() :])
            if not found and index + 1 < len(lines):
                following = lines[index + 1]
                found = _amounts(following) if not re.search(r"[A-Za-z]{4,}", following) else []
            if found and 1 <= found[-1] <= 10_000_000:
                return found[-1]
    return None


def _dates(line: str) -> list[date]:
    parts = [(int(y), int(m), int(d)) for y, m, d in _YEAR_FIRST.findall(line)]
    parts += [(int(y), int(m), int(d)) for d, m, y in _DAY_FIRST.findall(line)]
    parts += [(int(y), _MONTHS.get(m.lower(), 0), int(d)) for d, m, y in _DAY_MONTH.findall(line)]
    parts += [(int(y), _MONTHS.get(m.lower(), 0), int(d)) for m, d, y in _MONTH_DAY.findall(line)]
    found = []
    for year, month, day in parts:
        try:
            found.append(date(year + 2000 if year < 100 else year, month, day))
        except ValueError:
            continue
    return found


def find_date(lines: Sequence[str], today: date) -> date | None:
    """Day before month, as in India. Dates in the future or older than two years are ignored."""
    ordered = sorted(lines, key=lambda line: not re.search(r"\bdated?\b", line, re.I))
    return next((d for line in ordered for d in _dates(line) if today - OLDEST <= d <= today), None)


def find_shop(lines: Sequence[str], known: Mapping[str, str]) -> tuple[str | None, str | None]:
    """A shop we know by name, else the first line that looks like one. `known` maps names to slugs."""
    for line in lines:
        for name in sorted(known, key=len, reverse=True):
            if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", line, re.I):
                return None, known[name]
    for line in lines[:6]:
        text = line.strip(" -*=#:|")
        letters = sum(char.isalpha() for char in text)
        if letters >= 3 and letters * 2 >= len(text) and not _HEADING.search(text):
            return text[:100], None
    return None, None


def find_product(lines: Sequence[str]) -> str | None:
    """The first line under a heading such as "Item", without its numbers."""
    for index, line in enumerate(lines[:-1]):
        if _ITEMS.search(line) and not _amounts(line):
            text = re.sub(
                r"(\s+(₹|rs\.?|inr)?\s*[\d,.]+)+$", "", _GLUED.sub(" ", lines[index + 1]), flags=re.I
            )
            text = re.sub(r"^\d{1,2}[.)]?\s+", "", text).strip(" -|")
            return text[:120] if sum(char.isalpha() for char in text) >= 3 else None
    return None


def suggest(lines: Sequence[str], known: Mapping[str, str], today: date) -> Suggestion:
    name, slug = find_shop(lines, known)
    return Suggestion(name, slug, find_amount(lines), find_date(lines, today), find_product(lines))
