"""Valuation scenarios V1 to V9."""

from decimal import Decimal

import pytest

from app.cli import demo_data as demo
from app.engines.rules.models import RedemptionOption
from app.engines.valuation.engine import Preference, value_points
from tests.engines.data import GST, D, cobalt, content, only, purchase

OPTIONS = content(demo.aurora("5", "200")).redemption_options


def value(points: int, profile: str, options=OPTIONS, custom: str | None = None):
    preference = Preference(profile=profile, custom_inr_per_point=D(custom) if custom else None)
    return value_points(Decimal(points), options, preference, GST)


@pytest.mark.parametrize(
    ("profile", "rate", "amount", "warning"),
    [
        ("PRACTICAL", "0.326636", "1184.06", "UPPER_BOUND_VALUE"),
        ("CONSERVATIVE", "0.126636", "459.06", "CONFLICTING_SOURCE_VALUES"),
        ("TRAVEL", "0.476636", "1727.81", None),
    ],
)
def test_profiles(profile: str, rate: str, amount: str, warning: str | None):
    result = value(3625, profile)
    assert (result.per_point, result.value) == (D(rate), D(amount))
    assert warning is None or warning in result.warnings
    # The limited catalogue is only ever the upper end of the range.
    assert (result.lowest, result.highest) == (D("459.06"), D("2271.56"))


def test_monthly_limit_values_the_rest_lower():
    result = value(80000, "TRAVEL")
    assert result.value == D("33630.88")
    assert [a.points for a in result.allocations] == [50000, 30000]


def test_transfers_use_the_net_value():
    common = {"channel": "AIRLINE_TRANSFER", "label": "Partner"}
    two_to_one = RedemptionOption(
        option_key="x_air", points_per_target_unit=D(2), target_unit_value_estimate=D("0.60"), **common
    )
    with_fee = RedemptionOption(
        option_key="y_stay", points_per_target_unit=D(1), target_unit_value_estimate=D("0.30"),
        redemption_fee=D(199), **common,
    )  # fmt: skip
    result = value(5000, "TRAVEL", (with_fee, two_to_one))
    assert [r.net for r in result.rated] == [D("0.300000"), D("0.253036")]
    assert result.option_key == "x_air" and "TRANSFER_ESTIMATE" in result.warnings


def test_store_balance_is_face_value():
    result = only(purchase(150000), cobalt())
    assert (result.merchant_balance, result.reward_value, result.valuation) == (4500, 4500, None)


def test_custom_value_is_clamped():
    result = value(100, "CUSTOM", custom="2.00")
    assert result.per_point == D("0.65") and result.warnings == ("CUSTOM_VALUE_CLAMPED",)
    assert value(100, "CUSTOM", custom="0.30").value == D("30.00")


def test_nothing_usable_is_worth_nothing():
    suspended = tuple(o.model_copy(update={"availability": "SUSPENDED"}) for o in OPTIONS)
    result = value(1000, "PRACTICAL", suspended)
    assert result.value == 0 and result.warnings == ("NO_REDEMPTION_OPTION",)
    assert value(1000, "PRACTICAL", ()).value == 0


def test_preferred_style_missing_falls_back():
    only_travel = tuple(o for o in OPTIONS if o.channel == "TRAVEL_PORTAL")
    result = value(1000, "PRACTICAL", only_travel)
    assert result.option_key == "travel_portal" and "PROFILE_FALLBACK" in result.warnings
