import secrets
import time
from uuid import UUID


def new_id() -> UUID:
    """UUID version 7: time-ordered, so indexes stay compact and rows sort in the order they were made."""
    millis, remainder = divmod(time.time_ns(), 1_000_000)
    value = (millis & ((1 << 48) - 1)) << 80
    value |= 0x7 << 76
    value |= (remainder * 4096 // 1_000_000) << 64  # position within the millisecond
    value |= 0b10 << 62
    value |= secrets.randbits(62)
    return UUID(int=value)
