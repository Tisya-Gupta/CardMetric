"""Three-valued condition checks: a fact we do not have is UNKNOWN, never silently false or true."""

from collections.abc import Iterable, Sequence
from decimal import Decimal

from app.engines.purchase.models import CardInput, Mode, Purchase, Tri
from app.engines.rules import models as m

WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")


def tri(value: bool) -> Tri:
    return Tri.TRUE if value else Tri.FALSE


def negate(value: Tri) -> Tri:
    return {Tri.TRUE: Tri.FALSE, Tri.FALSE: Tri.TRUE}.get(value, Tri.UNKNOWN)


def all_of(values: Iterable[Tri]) -> Tri:
    found = set(values)
    if Tri.FALSE in found:
        return Tri.FALSE
    return Tri.UNKNOWN if Tri.UNKNOWN in found else Tri.TRUE


def helps(value: Tri, mode: Mode) -> bool:
    """Does something in the user's favour apply? Unknown counts only in the best case."""
    return value is Tri.TRUE or (value is Tri.UNKNOWN and mode is Mode.BEST)


def hurts(value: Tri, mode: Mode) -> bool:
    """Does something against the user apply? Unknown counts except in the best case."""
    return value is Tri.TRUE or (value is Tri.UNKNOWN and mode is not Mode.BEST)


def _in_ranges(mcc: str, ranges: Sequence[str]) -> bool:
    for item in ranges:
        first, _, last = item.partition("-")
        if first <= mcc <= (last or first):
            return True
    return False


def _mcc(ranges: Sequence[str], purchase: Purchase, mode: Mode) -> Tri:
    trusted = ("CONFIRMED", "LIKELY") if mode is Mode.EXPECTED else ("CONFIRMED", "LIKELY", "POSSIBLE")
    matches = {_in_ranges(e.mcc, ranges) for e in purchase.mccs if e.confidence in trusted}
    if len(matches) != 1:
        return Tri.UNKNOWN
    return tri(matches.pop())


def check(item: m.Condition, purchase: Purchase, card: CardInput, mode: Mode, charged: Decimal) -> Tri:
    content = card.rules.content if card.rules else m.RuleContent()
    match item:
        case m.MerchantInSet():
            result = tri(purchase.merchant_slug in content.merchant_sets.get(item.set_key, ()))
        case m.MccInSet():
            result = _mcc(content.mcc_sets.get(item.set_key, ()), purchase, mode)
        case m.CategoryIn():
            result = tri(purchase.category in item.categories)
        case m.ChannelIn():
            result = tri(purchase.channel in item.channels)
        case m.TxnTypeIn():
            result = tri(purchase.txn_type in item.types)
        case m.PaymentModeIn():
            result = tri(purchase.payment_mode in item.modes)
        case m.AmountAtLeast():
            result = tri((charged if item.basis == "CHARGED" else purchase.amount) >= item.amount)
        case m.AmountAtMost():
            result = tri((charged if item.basis == "CHARGED" else purchase.amount) <= item.amount)
        case m.DateWithin():
            result = tri(item.first_day <= purchase.purchase_date <= item.last_day)
        case m.DayOfWeekIn():
            result = tri(WEEKDAYS[purchase.purchase_date.weekday()] in item.days)
        case m.UserFactEquals():
            answer = purchase.answers.get(f"FACT:{item.fact}")
            result = Tri.UNKNOWN if answer is None else tri(answer == item.value)
        case m.IssuerIn():
            result = tri(card.issuer in item.issuers)
        case m.CardIn():
            result = tri(card.slug in item.cards)
        case m.NetworkIn():
            result = tri(card.network in item.networks)
        case m.EmiTenureIn():
            result = tri(purchase.emi_months in item.months)
    return negate(result) if item.negate else result
