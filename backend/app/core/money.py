from decimal import ROUND_DOWN, ROUND_FLOOR, ROUND_HALF_UP, Decimal

ZERO = Decimal(0)
ONE = Decimal(1)
PAISE = Decimal("0.01")


def q2(value: Decimal) -> Decimal:
    """Round to paise, half up. Used for stored and displayed rupee amounts."""
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


def q2_down(value: Decimal) -> Decimal:
    return value.quantize(PAISE, rounding=ROUND_DOWN)


def floor_whole(value: Decimal) -> Decimal:
    return value.to_integral_value(rounding=ROUND_FLOOR)


def plain(value: Decimal) -> str:
    """Decimal without exponent or trailing zeros: 3625.0000 -> '3625'."""
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


def group_indian(whole: str) -> str:
    if len(whole) <= 3:
        return whole
    head, tail = whole[:-3], whole[-3:]
    parts: list[str] = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join([*parts, tail])


def format_inr(value: Decimal) -> str:
    """₹1,45,000 or ₹1,184.06 with Indian digit grouping."""
    rounded = q2(value)
    sign = "-" if rounded < 0 else ""
    whole, paise = format(abs(rounded), "f").split(".")
    return f"{sign}₹{group_indian(whole)}" + ("" if paise == "00" else f".{paise}")


def format_quantity(value: Decimal) -> str:
    text = plain(abs(value))
    whole, _, fraction = text.partition(".")
    return ("-" if value < 0 else "") + group_indian(whole) + (f".{fraction}" if fraction else "")
