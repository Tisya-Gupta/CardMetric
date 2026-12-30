"""Plain-language descriptions of rules, shared by the card page and the explanations."""

from collections.abc import Mapping
from decimal import Decimal

from app.core.money import format_inr, format_quantity, plain
from app.engines.rules import models as m

UNIT_LABEL = {"POINTS": "points", "CASHBACK_INR": "cashback", "MERCHANT_BALANCE_INR": "store balance"}
PERIOD_LABEL = {
    "CALENDAR_MONTH": "calendar month",
    "STATEMENT_CYCLE": "statement cycle",
    "CALENDAR_QUARTER": "quarter",
    "CALENDAR_YEAR": "calendar year",
}
MODE_LABEL = {"FULL": "full payment", "NO_COST_EMI": "no-cost EMI", "STANDARD_EMI": "standard EMI"}
CHANNEL_LABEL = {"ONLINE": "online", "OFFLINE": "in store"}
TXN_LABEL = {
    "PURCHASE": "purchases",
    "WALLET_LOAD": "wallet loads",
    "RENT": "rent",
    "FUEL": "fuel",
    "GIFT_CARD": "gift cards",
}


def humanise(code: str) -> str:
    return code.replace("_", " ").replace("-", " ").lower()


def lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def join(items: list[str], word: str = "or") -> str:
    if len(items) <= 1:
        return "".join(items)
    return f"{', '.join(items[:-1])} {word} {items[-1]}"


def quantity(unit: str, value) -> str:
    if unit == "POINTS":
        return f"{format_quantity(value)} {'point' if value == 1 else 'points'}"
    return f"{format_inr(value)} {UNIT_LABEL[unit]}"


def rate(rule: m.EarnRule) -> str:
    extra = " extra" if rule.rate_semantics == "INCREMENTAL" else ""
    if rule.reward_unit != "POINTS":
        percent = rule.rate * 100 / rule.rate_basis_amount
        return f"{plain(percent.quantize(Decimal('0.01')))}%{extra} {UNIT_LABEL[rule.reward_unit]}"
    noun = "point" if rule.rate == 1 else "points"
    return f"{plain(rule.rate)}{extra} {noun} per {format_inr(rule.rate_basis_amount)}"


def condition(
    item: m.Condition, content: m.RuleContent | None = None, names: Mapping[str, str] | None = None
) -> str:
    names = names or {}
    match item:
        case m.MerchantInSet():
            slugs = content.merchant_sets.get(item.set_key, ()) if content else ()
            text = "at " + (
                join([names.get(s, humanise(s).title()) for s in slugs]) or humanise(item.set_key)
            )
        case m.MccInSet():
            text = f"where the shop's category code is in the list '{humanise(item.set_key)}'"
        case m.CategoryIn():
            text = f"for {join([humanise(c) for c in item.categories])}"
        case m.ChannelIn():
            text = join([CHANNEL_LABEL[c] for c in item.channels])
        case m.TxnTypeIn():
            text = f"for {join([TXN_LABEL[t] for t in item.types])}"
        case m.PaymentModeIn():
            text = f"with {join([MODE_LABEL[p] for p in item.modes])}"
        case m.AmountAtLeast():
            text = f"when the {_basis(item.basis)} is at least {format_inr(item.amount)}"
        case m.AmountAtMost():
            text = f"when the {_basis(item.basis)} is at most {format_inr(item.amount)}"
        case m.DateWithin():
            text = f"from {_day(item.first_day)} to {_day(item.last_day)}"
        case m.DayOfWeekIn():
            text = f"on {join([d.title() for d in item.days])}"
        case m.UserFactEquals():
            text = f"if '{humanise(item.fact)}' is {'yes' if item.value else 'no'}"
        case m.IssuerIn():
            text = f"with {join([names.get(i, i) for i in item.issuers])} cards"
        case m.CardIn():
            text = f"with {join([names.get(c, humanise(c).title()) for c in item.cards])}"
        case m.NetworkIn():
            text = f"on {join([n.title() for n in item.networks])}"
        case m.EmiTenureIn():
            text = f"for EMI over {join([str(t) for t in item.months])} months"
    return f"not {text}" if item.negate else text


def _basis(basis: str) -> str:
    return "price before discounts" if basis == "PRE_DISCOUNT" else "amount charged"


def _day(value) -> str:
    return f"{value.day} {value:%b %Y}"


def cap(item: m.RewardCap, unit: str = "POINTS") -> str:
    if item.cap_unit == "SPEND_INR":
        amount = f"spending of {format_inr(item.cap_amount)}"
    else:
        amount = quantity(unit, item.cap_amount)
    return f"{amount} per {PERIOD_LABEL[item.period]}"


def fee(item: m.FeeRule) -> str:
    gst = " + GST" if item.gst_applicable else ""
    match item.fee_type:
        case "TXN_PERCENT":
            return f"{plain(item.amount)}%{gst} on the transaction"
        case "EMI_INTEREST_APR":
            return f"{plain(item.amount)}% a year on EMI"
        case "EMI_PROCESSING":
            return f"{format_inr(item.amount)}{gst} EMI processing fee"
        case "TXN_FLAT":
            return f"{format_inr(item.amount)}{gst} per transaction"
    label = "annual fee" if item.fee_type == "ANNUAL" else "joining fee"
    waiver = (
        f", waived at {format_inr(item.waiver_annual_spend)} yearly spend" if item.waiver_annual_spend else ""
    )
    return f"{format_inr(item.amount)}{gst} {label}{waiver}"
