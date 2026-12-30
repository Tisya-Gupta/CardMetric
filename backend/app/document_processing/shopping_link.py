"""Reads the text of a shopping link. The address is never opened."""

import re
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

_NOISE = re.compile(r"^(p|dp|gp|buy|product|products|item|itm\w*|ref=.*|s|shop|store|catalog)$", re.I)


@dataclass(frozen=True)
class Link:
    host: str
    product: str | None


def read_link(url: str) -> Link | None:
    """None when the text is not a normal web address."""
    text = url.strip()
    if "://" not in text:
        text = f"https://{text}"
    try:
        parts = urlsplit(text)
        host, port = parts.hostname, parts.port
    except ValueError:
        return None
    if (
        parts.scheme not in ("http", "https")
        or not host
        or parts.username is not None
        or port not in (None, 80, 443)
    ):
        return None
    if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", host):
        return None
    return Link(host=host.removeprefix("www."), product=_product(parts.path))


def _product(path: str) -> str | None:
    """The longest part of the path made of several words, for example samsung-galaxy-m35-5g."""
    best: list[str] = []
    for segment in path.split("/"):
        if _NOISE.match(segment):
            continue
        words = [w for w in re.split(r"[-_+\s]+", re.sub(r"\.html?$", "", unquote(segment))) if w]
        words = [re.sub(r"[^\w.()&']", "", w) for w in words]
        words = [w for w in words if w]
        if sum(any(c.isalpha() for c in w) for w in words) >= 2 and len(words) > len(best):
            best = words
    if not best:
        return None
    if best[-1].isdigit() and len(best[-1]) >= 5:  # an article number, not part of the name
        best.pop()
    text = " ".join(best)[:120].rsplit(" ", 1)[0] if len(" ".join(best)) > 120 else " ".join(best)
    return " ".join(w if any(c.isupper() for c in w) else w[:1].upper() + w[1:] for w in text.split())


def belongs_to(host: str, domain: str) -> bool:
    return host == domain or host.endswith(f".{domain}")
