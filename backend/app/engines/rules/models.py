"""The rule language. Card terms are data in these shapes; nothing here is executable."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, StringConstraints, model_validator

from app.core.money import plain

RULES_SCHEMA_VERSION = 1

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,59}$")]
Code = Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Z0-9_]{1,59}$")]
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")]
MccRange = Annotated[str, StringConstraints(pattern=r"^\d{4}(-\d{4})?$")]
Number = Annotated[Decimal, PlainSerializer(plain, return_type=str, when_used="json")]
Amount = Annotated[Number, Field(ge=0, le=Decimal("999999999999.99"), decimal_places=2)]
Rate = Annotated[Number, Field(ge=0, le=100_000, decimal_places=6)]

RewardUnit = Literal["POINTS", "CASHBACK_INR", "MERCHANT_BALANCE_INR"]
PaymentMode = Literal["FULL", "NO_COST_EMI", "STANDARD_EMI"]
Channel = Literal["ONLINE", "OFFLINE"]
TxnType = Literal["PURCHASE", "WALLET_LOAD", "RENT", "FUEL", "GIFT_CARD"]
AmountBasis = Literal["PRE_DISCOUNT", "CHARGED"]
Weekday = Literal["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
RoundingMethod = Literal["FLOOR_BLOCKS", "PRO_RATA_FLOOR", "PRO_RATA_HALF_UP", "PRO_RATA_2DP_DOWN"]
CapPeriod = Literal["CALENDAR_MONTH", "STATEMENT_CYCLE", "CALENDAR_QUARTER", "CALENDAR_YEAR"]


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# --- Conditions -------------------------------------------------------------------------------------


class ConditionBase(Frozen):
    negate: bool = False


class MerchantInSet(ConditionBase):
    type: Literal["MERCHANT_IN_SET"] = "MERCHANT_IN_SET"
    set_key: Key


class MccInSet(ConditionBase):
    type: Literal["MCC_IN_SET"] = "MCC_IN_SET"
    set_key: Key


class CategoryIn(ConditionBase):
    type: Literal["CATEGORY_IN"] = "CATEGORY_IN"
    categories: tuple[Code, ...] = Field(min_length=1)


class ChannelIn(ConditionBase):
    type: Literal["CHANNEL_IN"] = "CHANNEL_IN"
    channels: tuple[Channel, ...] = Field(min_length=1)


class TxnTypeIn(ConditionBase):
    type: Literal["TXN_TYPE_IN"] = "TXN_TYPE_IN"
    types: tuple[TxnType, ...] = Field(min_length=1)


class PaymentModeIn(ConditionBase):
    type: Literal["PAYMENT_MODE_IN"] = "PAYMENT_MODE_IN"
    modes: tuple[PaymentMode, ...] = Field(min_length=1)


class AmountAtLeast(ConditionBase):
    type: Literal["AMOUNT_AT_LEAST"] = "AMOUNT_AT_LEAST"
    amount: Amount
    basis: AmountBasis = "PRE_DISCOUNT"


class AmountAtMost(ConditionBase):
    type: Literal["AMOUNT_AT_MOST"] = "AMOUNT_AT_MOST"
    amount: Amount
    basis: AmountBasis = "PRE_DISCOUNT"


class DateWithin(ConditionBase):
    """Both ends inclusive, as banks write them."""

    type: Literal["DATE_WITHIN"] = "DATE_WITHIN"
    first_day: date
    last_day: date


class DayOfWeekIn(ConditionBase):
    type: Literal["DAY_OF_WEEK_IN"] = "DAY_OF_WEEK_IN"
    days: tuple[Weekday, ...] = Field(min_length=1)


class UserFactEquals(ConditionBase):
    type: Literal["USER_FACT_EQUALS"] = "USER_FACT_EQUALS"
    fact: Code
    value: bool = True
    question: str = Field(min_length=5, max_length=200)


class IssuerIn(ConditionBase):
    type: Literal["ISSUER_IN"] = "ISSUER_IN"
    issuers: tuple[Code, ...] = Field(min_length=1)


class CardIn(ConditionBase):
    type: Literal["CARD_IN"] = "CARD_IN"
    cards: tuple[Slug, ...] = Field(min_length=1)


class NetworkIn(ConditionBase):
    type: Literal["NETWORK_IN"] = "NETWORK_IN"
    networks: tuple[Code, ...] = Field(min_length=1)


class EmiTenureIn(ConditionBase):
    type: Literal["EMI_TENURE_IN"] = "EMI_TENURE_IN"
    months: tuple[int, ...] = Field(min_length=1)


Condition = Annotated[
    MerchantInSet
    | MccInSet
    | CategoryIn
    | ChannelIn
    | TxnTypeIn
    | PaymentModeIn
    | AmountAtLeast
    | AmountAtMost
    | DateWithin
    | DayOfWeekIn
    | UserFactEquals
    | IssuerIn
    | CardIn
    | NetworkIn
    | EmiTenureIn,
    Field(discriminator="type"),
]


# --- Rule content -----------------------------------------------------------------------------------


class Sourced(Frozen):
    citation_id: UUID | None = None


class EarnRule(Sourced):
    rule_key: Key
    description: str = Field(min_length=3, max_length=200)
    reward_unit: RewardUnit
    rate: Rate
    rate_basis_amount: Annotated[Number, Field(gt=0, le=1_000_000, decimal_places=2)]
    # TOTAL rules in one exclusive group compete; INCREMENTAL rules add to the others.
    rate_semantics: Literal["TOTAL", "INCREMENTAL"] = "TOTAL"
    rounding_method: RoundingMethod = "FLOOR_BLOCKS"
    reward_base: Literal["CHARGED_AMOUNT", "PRE_DISCOUNT_AMOUNT"] = "CHARGED_AMOUNT"
    min_txn_amount: Amount | None = None
    per_txn_cap: Annotated[Number, Field(gt=0, decimal_places=2)] | None = None
    cap_key: Key | None = None
    exclusive_group: Key | None = None
    priority: int = Field(default=0, ge=0, le=1000)
    posting_lag_days: int = Field(default=45, ge=0, le=365)
    refund_method: Literal["RECOMPUTE_NET", "PRO_RATA", "FULL_REVERSAL"] = "RECOMPUTE_NET"
    conditions: tuple[Condition, ...] = ()


class ExclusionRule(Sourced):
    rule_key: Key
    description: str = Field(min_length=3, max_length=200)
    excludes_rule_keys: tuple[Key, ...] = ()  # empty = every earn rule
    conditions: tuple[Condition, ...] = Field(min_length=1)


class RewardCap(Sourced):
    cap_key: Key
    cap_unit: Literal["REWARD", "SPEND_INR"] = "REWARD"
    cap_amount: Annotated[Number, Field(gt=0, le=1_000_000_000, decimal_places=2)]
    period: CapPeriod = "CALENDAR_MONTH"
    interpretation_note: str = Field(default="", max_length=300)


class FeeRule(Sourced):
    fee_key: Key
    fee_type: Literal["JOINING", "ANNUAL", "TXN_PERCENT", "TXN_FLAT", "EMI_PROCESSING", "EMI_INTEREST_APR"]
    amount: Rate = Field(description="Rupees for flat fees, percent for TXN_PERCENT and EMI_INTEREST_APR")
    gst_applicable: bool = True
    waiver_annual_spend: Amount | None = None
    conditions: tuple[Condition, ...] = ()


class RedemptionOption(Sourced):
    option_key: Key
    label: str = Field(min_length=3, max_length=120)
    channel: Literal[
        "STATEMENT_CREDIT",
        "PRODUCT_CATALOGUE",
        "VOUCHER",
        "TRAVEL_PORTAL",
        "AIRLINE_TRANSFER",
        "HOTEL_TRANSFER",
    ]
    # Rupee value per point, or for transfers: points per partner unit and our estimate of that unit.
    inr_per_point: Annotated[Number, Field(gt=0, le=100, decimal_places=6)] | None = None
    points_per_target_unit: Annotated[Number, Field(gt=0, le=1000, decimal_places=6)] | None = None
    target_unit_value_estimate: Annotated[Number, Field(gt=0, le=100, decimal_places=6)] | None = None
    min_points: Annotated[Number, Field(ge=0, decimal_places=2)] | None = None
    redemption_fee: Amount = Decimal(0)
    fee_gst_applicable: bool = True
    monthly_cap_points: Annotated[Number, Field(gt=0, decimal_places=2)] | None = None
    max_share_of_booking: Annotated[Number, Field(gt=0, le=1, decimal_places=4)] | None = None
    is_upper_bound: bool = False
    has_conflicting_sources: bool = False
    availability: Literal["AVAILABLE", "LIMITED", "SUSPENDED"] = "AVAILABLE"
    restrictions: str = Field(default="", max_length=400)

    @model_validator(mode="after")
    def one_way_to_value(self) -> "RedemptionOption":
        transfer = (self.points_per_target_unit, self.target_unit_value_estimate)
        if (self.inr_per_point is None) == (None in transfer):
            raise ValueError("Give either a rupee value per point, or a transfer ratio with a unit estimate")
        return self


class UnmodelledTerm(Sourced):
    description: str = Field(min_length=5, max_length=400)
    impact: Literal["MAY_INCREASE", "MAY_DECREASE", "UNKNOWN"] = "UNKNOWN"


class TestCase(Frozen):
    """A purchase with a result worked out by hand from the source. Publishing is blocked when it fails."""

    __test__ = False  # not a pytest class

    case_key: Key
    description: str = Field(min_length=3, max_length=200)
    amount: Annotated[Number, Field(gt=0, le=10_000_000, decimal_places=2)]
    merchant_slug: Slug | None = None
    category: Code = "OTHER"
    channel: Channel = "ONLINE"
    txn_type: TxnType = "PURCHASE"
    payment_mode: PaymentMode = "FULL"
    mcc: Annotated[str, StringConstraints(pattern=r"^\d{4}$")] | None = None
    facts: dict[Code, bool] = Field(default_factory=dict)
    expected_points: Amount = Decimal(0)
    expected_cashback: Amount = Decimal(0)


class RuleContent(Frozen):
    """Everything one rule version says about a card."""

    points_expiry_months: int | None = Field(default=None, ge=1, le=120)
    earn_rules: tuple[EarnRule, ...] = Field(default=(), max_length=40)
    exclusion_rules: tuple[ExclusionRule, ...] = Field(default=(), max_length=40)
    caps: tuple[RewardCap, ...] = Field(default=(), max_length=20)
    merchant_sets: dict[Key, tuple[Slug, ...]] = Field(default_factory=dict)
    mcc_sets: dict[Key, tuple[MccRange, ...]] = Field(default_factory=dict)
    fees: tuple[FeeRule, ...] = Field(default=(), max_length=20)
    redemption_options: tuple[RedemptionOption, ...] = Field(default=(), max_length=20)
    unmodelled_terms: tuple[UnmodelledTerm, ...] = Field(default=(), max_length=20)
    test_cases: tuple[TestCase, ...] = Field(default=(), max_length=40)


class RuleSet(Frozen):
    """One published version, ready for calculation."""

    version_id: UUID
    version_number: int
    valid_from: date
    valid_to: date | None
    content_hash: str
    last_verified_on: date
    content: RuleContent
