from decimal import Decimal

from app.core.money import ONE, ZERO, q2
from app.engines.rules.models import Frozen


class EmiCost(Frozen):
    principal: Decimal
    monthly: Decimal
    interest: Decimal
    gst_on_interest: Decimal


def emi_cost(price: Decimal, months: int, apr: Decimal, gst: Decimal, *, no_cost: bool) -> EmiCost:
    """Reducing-balance schedule in whole paise, as a bank prints it.

    In a no-cost EMI the shop lowers the price so that the instalments add up to the original price.
    """
    rate = apr / 1200
    growth = (ONE + rate) ** months
    factor = rate * growth / (growth - ONE) if rate else ONE / months
    principal = q2(price / (months * factor)) if no_cost else price
    monthly = q2(principal * factor)
    balance, interest, tax = principal, ZERO, ZERO
    for _ in range(months):
        due = q2(balance * rate)
        interest += due
        tax += q2(due * gst)
        balance -= monthly - due
    return EmiCost(principal=principal, monthly=monthly, interest=interest, gst_on_interest=tax)
