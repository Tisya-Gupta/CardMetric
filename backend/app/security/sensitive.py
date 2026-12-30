import re

_CANDIDATE = re.compile(r"(?:\d[ \-]?){13,19}")


def _luhn_valid(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        number = int(char)
        if index % 2 == 1:
            number = number * 2 - 9 if number > 4 else number * 2
        total += number
    return total % 10 == 0


def contains_card_number(text: str) -> bool:
    for match in _CANDIDATE.finditer(text):
        digits = re.sub(r"\D", "", match.group())
        if 13 <= len(digits) <= 19 and len(set(digits)) > 1 and _luhn_valid(digits):
            return True
    return False


def reject_card_numbers(text: str | None) -> str | None:
    """Pydantic validator body for free-text fields."""
    if text and contains_card_number(text):
        raise ValueError("We never need card numbers. Please remove it.")
    return text
