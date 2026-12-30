import re
import unicodedata


def normalise(text: str) -> str:
    """Ignore layout: whitespace, quote styles, dashes and case do not change what a sentence says."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.translate(str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-"}))
    return re.sub(r"\s+", " ", text).strip()


def quote_found(quote: str, page_text: str) -> bool:
    needle = normalise(quote)
    return len(needle) >= 8 and needle in normalise(page_text)
