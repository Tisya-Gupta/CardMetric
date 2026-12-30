from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError

_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("timing-equaliser")

COMMON_PASSWORDS = {
    "password12", "password123", "1234567890", "qwertyuiop", "iloveyou12", "administrator",
    "letmein1234", "welcome123", "india12345", "abcdefghij", "0123456789", "passwordpassword",
}  # fmt: skip


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Always performs one hash check, so unknown accounts take as long as known ones."""
    try:
        matched = _hasher.verify(password_hash or _DUMMY_HASH, password)
    except (Argon2Error, InvalidHashError):
        return False
    return matched and password_hash is not None


def is_common(password: str) -> bool:
    lowered = password.lower()
    return lowered in COMMON_PASSWORDS or len(set(lowered)) < 4
