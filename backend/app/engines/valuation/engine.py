"""What reward points are realistically worth. The highest advertised value is never the default."""

from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import Field

from app.core.money import ONE, ZERO, q2
from app.engines.rules.models import Frozen, RedemptionOption

# Redemption fees are charged per request, so they are spread over a typical request.
REFERENCE_BATCH = Decimal(5000)
RATE_STEP = Decimal("0.000001")

Profile = Literal["CONSERVATIVE", "PRACTICAL", "TRAVEL", "CUSTOM"]
CONSERVATIVE = frozenset({"STATEMENT_CREDIT"})
PRACTICAL = CONSERVATIVE | {"PRODUCT_CATALOGUE", "VOUCHER"}
TRAVEL = PRACTICAL | {"TRAVEL_PORTAL", "AIRLINE_TRANSFER", "HOTEL_TRANSFER"}


class Preference(Frozen):
    profile: Profile = "PRACTICAL"
    custom_inr_per_point: Decimal | None = None


class RatedOption(Frozen):
    option: RedemptionOption
    gross: Decimal
    fee_per_point: Decimal
    net: Decimal
    is_estimate: bool = False


class Allocation(Frozen):
    option_key: str
    points: Decimal
    value: Decimal


class Valuation(Frozen):
    points: Decimal = ZERO
    value: Decimal = ZERO
    per_point: Decimal = ZERO
    option_key: str | None = None
    label: str | None = None
    lowest: Decimal = ZERO
    highest: Decimal = ZERO
    warnings: tuple[str, ...] = ()
    allocations: tuple[Allocation, ...] = ()
    rated: tuple[RatedOption, ...] = Field(default=(), repr=False)


def rate_option(option: RedemptionOption, gst: Decimal) -> RatedOption:
    if option.inr_per_point is not None:
        gross = option.inr_per_point
    else:
        assert option.points_per_target_unit and option.target_unit_value_estimate  # noqa: S101
        gross = option.target_unit_value_estimate / option.points_per_target_unit
    fee = option.redemption_fee * (ONE + (gst if option.fee_gst_applicable else ZERO))
    fee_per_point = fee / max(option.min_points or ZERO, REFERENCE_BATCH)
    return RatedOption(
        option=option,
        gross=gross.quantize(RATE_STEP, rounding=ROUND_HALF_UP),
        fee_per_point=fee_per_point.quantize(RATE_STEP, rounding=ROUND_HALF_UP),
        net=max(gross - fee_per_point, ZERO).quantize(RATE_STEP, rounding=ROUND_HALF_UP),
        is_estimate=option.inr_per_point is None,
    )


def _choose(rated: Sequence[RatedOption], profile: Profile) -> tuple[list[RatedOption], bool]:
    """Usable options, best first for this profile, and whether we had to look outside the profile."""
    available = [r for r in rated if r.option.availability == "AVAILABLE"]
    by_value = sorted(available, key=lambda r: (-r.net, r.option.option_key))
    channels = {"CONSERVATIVE": CONSERVATIVE, "TRAVEL": TRAVEL}.get(profile, PRACTICAL)
    inside = [r for r in by_value if r.option.channel in channels]
    if profile == "CONSERVATIVE":
        inside.reverse()
    if inside:
        return inside, False
    # Nothing in the style the user prefers: use the least valuable option that can really be used.
    return by_value[::-1], bool(by_value)


def value_points(
    points: Decimal, options: Sequence[RedemptionOption], preference: Preference, gst: Decimal
) -> Valuation:
    rated = tuple(sorted((rate_option(o, gst) for o in options), key=lambda r: (-r.net, r.option.option_key)))
    usable = [r for r in rated if r.option.availability != "SUSPENDED"]
    if not usable:
        return Valuation(points=points, warnings=("NO_REDEMPTION_OPTION",), rated=rated)
    lowest = q2(min(r.net for r in usable) * points)
    highest = q2(max(r.net for r in usable) * points)

    if preference.profile == "CUSTOM" and preference.custom_inr_per_point is not None:
        ceiling = max(r.gross for r in usable)
        rate = min(preference.custom_inr_per_point, ceiling)
        clamped = preference.custom_inr_per_point > ceiling
        return Valuation(
            points=points, value=q2(points * rate), per_point=rate, option_key="custom",
            label="your own value", lowest=lowest, highest=highest, rated=rated,
            warnings=("CUSTOM_VALUE_CLAMPED",) if clamped else (),
        )  # fmt: skip

    order, fell_back = _choose(usable, preference.profile)
    if not order:
        return Valuation(
            points=points, lowest=lowest, highest=highest, rated=rated, warnings=("NO_REDEMPTION_OPTION",)
        )
    chosen = order[0]
    remaining, total, allocations = points, ZERO, []
    for item in order:
        limit = item.option.monthly_cap_points
        take = remaining if limit is None else min(remaining, limit)
        if take > 0:
            total += take * item.net
            allocations.append(
                Allocation(option_key=item.option.option_key, points=take, value=q2(take * item.net))
            )
            remaining -= take
        if remaining == 0:
            break

    warnings = []
    if fell_back:
        warnings.append("PROFILE_FALLBACK")
    if chosen.option.is_upper_bound:
        warnings.append("UPPER_BOUND_VALUE")
    if chosen.option.has_conflicting_sources:
        warnings.append("CONFLICTING_SOURCE_VALUES")
    if chosen.is_estimate:
        warnings.append("TRANSFER_ESTIMATE")
    if chosen.option.min_points and points < chosen.option.min_points:
        warnings.append("BELOW_MIN_REDEMPTION")
    if len(allocations) > 1 or remaining > 0:
        warnings.append("MONTHLY_LIMIT")
    return Valuation(
        points=points, value=q2(total), per_point=chosen.net, option_key=chosen.option.option_key,
        label=chosen.option.label, lowest=lowest, highest=highest, warnings=tuple(warnings),
        allocations=tuple(allocations), rated=rated,
    )  # fmt: skip
