"""Fictional banks, cards and shops for local development and tests. No real product is described here."""

from datetime import date
from typing import Any

# name, slug, channel, domain, usual category, category code, how sure we are of the code
MERCHANTS = [
    ("ShopKart (demo)", "shopkart", "ONLINE", "shopkart.example", "ELECTRONICS", "5311", "LIKELY"),
    ("GadgetHub (demo)", "gadgethub", "BOTH", "gadgethub.example", "SMARTPHONES", "5732", "LIKELY"),
    ("StyleStreet (demo)", "stylestreet", "ONLINE", "stylestreet.example", "FASHION", "5651", "LIKELY"),
    ("FreshBasket (demo)", "freshbasket", "BOTH", "freshbasket.example", "GROCERIES", "5411", "CONFIRMED"),
    ("Spice Route Kitchen (demo)", "spice-route", "OFFLINE", None, "DINING", "5812", "CONFIRMED"),
    ("QuickBite (demo)", "quickbite", "ONLINE", "quickbite.example", "FOOD_DELIVERY", "5814", "POSSIBLE"),
    ("SkyTrip (demo)", "skytrip", "ONLINE", "skytrip.example", "FLIGHTS", "4722", "LIKELY"),
    ("CineBox (demo)", "cinebox", "BOTH", "cinebox.example", "ENTERTAINMENT", "7832", "LIKELY"),
]

ISSUERS = [
    ("Aurora Bank (demo)", "AURORA", "https://aurora-bank.example"),
    ("Boreal Bank (demo)", "BOREAL", "https://boreal-bank.example"),
    ("Cobalt Bank (demo)", "COBALT", "https://cobalt-bank.example"),
    ("Dune Bank (demo)", "DUNE", "https://dune-bank.example"),
    ("Everglade Bank (demo)", "EVERGLADE", "https://everglade-bank.example"),
]

NOT_ON_EMI = {"type": "PAYMENT_MODE_IN", "modes": ["NO_COST_EMI", "STANDARD_EMI"]}
EXCLUDED_TYPES = {"type": "TXN_TYPE_IN", "types": ["FUEL", "RENT", "WALLET_LOAD"]}


def _fee(amount: str, waiver: str, quote: str) -> dict[str, Any]:
    return {
        "fee_key": "annual_fee",
        "fee_type": "ANNUAL",
        "amount": amount,
        "waiver_annual_spend": waiver,
        "quote": quote,
    }


def aurora(points: str, block: str) -> dict[str, Any]:
    return {
        "points_expiry_months": 36,
        "merchant_sets": {"bonus_partners": ["stylestreet", "gadgethub", "skytrip"]},
        "earn_rules": [
            {
                "rule_key": "base_earn",
                "description": "Base reward points on retail spends",
                "reward_unit": "POINTS",
                "rate": points,
                "rate_basis_amount": block,
                "min_txn_amount": block,
                "posting_lag_days": 5,
                "quote": f"Earn {points} reward points per ₹{block} spent on retail purchases of ₹{block} or more.",
            },
            {
                "rule_key": "partner_bonus",
                "description": "Bonus points at partner shops",
                "reward_unit": "POINTS",
                "rate": "20",
                "rate_basis_amount": "200",
                "rate_semantics": "INCREMENTAL",
                "min_txn_amount": "200",
                "cap_key": "partner_bonus_month",
                "posting_lag_days": 45,
                "conditions": [{"type": "MERCHANT_IN_SET", "set_key": "bonus_partners"}],
                "quote": "Earn 20 additional reward points per ₹200 at StyleStreet, GadgetHub and SkyTrip.",
            },
        ],
        "exclusion_rules": [
            {
                "rule_key": "excluded_spends",
                "description": "No points on fuel, rent and wallet loads",
                "conditions": [EXCLUDED_TYPES],
                "quote": "Fuel, rent and wallet loads do not earn reward points.",
            },
            {
                "rule_key": "emi_spends",
                "description": "No points on EMI purchases",
                "conditions": [NOT_ON_EMI],
                "quote": "Purchases converted to EMI at checkout do not earn reward points.",
            },
        ],
        "caps": [
            {
                "cap_key": "partner_bonus_month",
                "cap_amount": "5000",
                "period": "CALENDAR_MONTH",
                "interpretation_note": "Applies to bonus points only, not base points",
                "quote": "Additional partner points are capped at 5,000 points per calendar month.",
            }
        ],
        "fees": [
            _fee("2500", "400000", "Annual fee of ₹2,500 plus GST, waived on yearly spends of ₹4,00,000."),
            {
                "fee_key": "wallet_load_fee",
                "fee_type": "TXN_PERCENT",
                "amount": "1",
                "conditions": [{"type": "TXN_TYPE_IN", "types": ["WALLET_LOAD"]}],
                "quote": "A fee of 1% plus GST applies to wallet loads.",
            },
        ],
        "redemption_options": [
            {
                "option_key": "statement_credit",
                "label": "Statement credit",
                "channel": "STATEMENT_CREDIT",
                "inr_per_point": "0.15",
                "redemption_fee": "99",
                "has_conflicting_sources": True,
                "restrictions": "The fees page and the terms disagree on this value; the lower one is used",
                "quote": "1 reward point = ₹0.15 when redeemed as statement credit.",
            },
            {
                "option_key": "vouchers",
                "label": "Vouchers",
                "channel": "VOUCHER",
                "inr_per_point": "0.35",
                "redemption_fee": "99",
                "is_upper_bound": True,
                "restrictions": "Value depends on the voucher you choose",
                "quote": "1 reward point = up to ₹0.35 on vouchers and catalogue products.",
            },
            {
                "option_key": "travel_portal",
                "label": "Flights and hotels on the bank's portal",
                "channel": "TRAVEL_PORTAL",
                "inr_per_point": "0.50",
                "redemption_fee": "99",
                "max_share_of_booking": "0.7",
                "monthly_cap_points": "50000",
                "quote": "1 reward point = ₹0.50 on flights and hotels, for up to 70% of the booking value and 50,000 points per month.",
            },
            {
                "option_key": "gold_catalogue",
                "label": "Gold member catalogue",
                "channel": "PRODUCT_CATALOGUE",
                "inr_per_point": "0.65",
                "redemption_fee": "99",
                "availability": "LIMITED",
                "restrictions": "Selected products only, while stocks last",
                "quote": "1 reward point = ₹0.65 on selected products of the Gold catalogue, while stocks last.",
            },
        ],
    }


BOREAL: dict[str, Any] = {
    "points_expiry_months": 24,
    "merchant_sets": {"click_partners": ["freshbasket", "cinebox"]},
    "earn_rules": [
        {
            "rule_key": "base_earn",
            "description": "Base reward points",
            "reward_unit": "POINTS",
            "rate": "1",
            "rate_basis_amount": "100",
            "posting_lag_days": 5,
            "quote": "Earn 1 reward point per ₹100 spent.",
        },
        {
            "rule_key": "partner_10x",
            "description": "10X points at online partners",
            "reward_unit": "POINTS",
            "rate": "9",
            "rate_basis_amount": "100",
            "rate_semantics": "INCREMENTAL",
            "exclusive_group": "accelerated",
            "priority": 20,
            "cap_key": "partner_10x_month",
            "conditions": [
                {"type": "MERCHANT_IN_SET", "set_key": "click_partners"},
                {"type": "CHANNEL_IN", "channels": ["ONLINE"]},
            ],
            "quote": "Earn 10X reward points, that is 9 additional reward points per ₹100, online at FreshBasket and CineBox.",
        },
        {
            "rule_key": "online_5x",
            "description": "5X points on other online spends",
            "reward_unit": "POINTS",
            "rate": "4",
            "rate_basis_amount": "100",
            "rate_semantics": "INCREMENTAL",
            "exclusive_group": "accelerated",
            "priority": 10,
            "cap_key": "online_5x_month",
            "conditions": [{"type": "CHANNEL_IN", "channels": ["ONLINE"]}],
            "quote": "Earn 5X reward points, that is 4 additional reward points per ₹100, on all other online spends.",
        },
    ],
    "exclusion_rules": [
        {
            "rule_key": "excluded_spends",
            "description": "No points on fuel, rent and wallet loads",
            "conditions": [EXCLUDED_TYPES],
            "quote": "No reward points on fuel, rent or wallet loads.",
        }
    ],
    "caps": [
        {
            "cap_key": "partner_10x_month",
            "cap_amount": "10000",
            "quote": "10X reward points are capped at 10,000 points per calendar month.",
        },
        {
            "cap_key": "online_5x_month",
            "cap_amount": "10000",
            "interpretation_note": "The document does not say whether the cap includes base points; bonus only is assumed",
            "quote": "5X reward points are capped at 10,000 points per calendar month.",
        },
    ],
    "fees": [_fee("499", "100000", "Annual fee of ₹499 plus GST, waived on yearly spends of ₹1,00,000.")],
    "redemption_options": [
        {
            "option_key": "voucher",
            "label": "Vouchers",
            "channel": "VOUCHER",
            "inr_per_point": "0.25",
            "quote": "1 reward point = ₹0.25 on vouchers.",
        }
    ],
    "unmodelled_terms": [
        {
            "description": "A redemption fee may apply. The document does not state the amount.",
            "impact": "MAY_DECREASE",
            "quote": "A redemption fee may apply as notified from time to time.",
        }
    ],
}

COBALT: dict[str, Any] = {
    "merchant_sets": {"store": ["shopkart"]},
    "earn_rules": [
        {
            "rule_key": "store_members",
            "description": "5% back at ShopKart for Plus members",
            "reward_unit": "MERCHANT_BALANCE_INR",
            "rate": "5",
            "rate_basis_amount": "100",
            "rounding_method": "PRO_RATA_FLOOR",
            "exclusive_group": "store_rate",
            "priority": 10,
            "posting_lag_days": 3,
            "conditions": [
                {"type": "MERCHANT_IN_SET", "set_key": "store"},
                {
                    "type": "USER_FACT_EQUALS",
                    "fact": "SHOPKART_PLUS_MEMBER",
                    "value": True,
                    "question": "Are you a ShopKart Plus member?",
                },
            ],
            "quote": "ShopKart Plus members earn 5% back at ShopKart as ShopKart balance.",
        },
        {
            "rule_key": "store_standard",
            "description": "3% back at ShopKart",
            "reward_unit": "MERCHANT_BALANCE_INR",
            "rate": "3",
            "rate_basis_amount": "100",
            "rounding_method": "PRO_RATA_FLOOR",
            "exclusive_group": "store_rate",
            "priority": 5,
            "posting_lag_days": 3,
            "conditions": [{"type": "MERCHANT_IN_SET", "set_key": "store"}],
            "quote": "All other customers earn 3% back at ShopKart as ShopKart balance.",
        },
        {
            "rule_key": "elsewhere",
            "description": "1% back everywhere else",
            "reward_unit": "MERCHANT_BALANCE_INR",
            "rate": "1",
            "rate_basis_amount": "100",
            "rounding_method": "PRO_RATA_FLOOR",
            "exclusive_group": "store_rate",
            "priority": 1,
            "posting_lag_days": 3,
            "quote": "Earn 1% back on every other purchase as ShopKart balance.",
        },
    ],
    "exclusion_rules": [
        {
            "rule_key": "emi_spends",
            "description": "No rewards on EMI purchases",
            "conditions": [NOT_ON_EMI],
            "quote": "EMI purchases are not eligible for rewards.",
        },
        {
            "rule_key": "excluded_spends",
            "description": "No rewards on fuel, rent and wallet loads",
            "conditions": [EXCLUDED_TYPES],
            "quote": "Fuel, rent and wallet loads are not eligible for rewards.",
        },
    ],
    "fees": [
        {
            "fee_key": "annual_fee",
            "fee_type": "ANNUAL",
            "amount": "0",
            "gst_applicable": False,
            "quote": "There is no joining fee and no annual fee.",
        }
    ],
}

DUNE: dict[str, Any] = {
    "mcc_sets": {"restaurants": ["5811-5814"]},
    "earn_rules": [
        {
            "rule_key": "dining",
            "description": "10% cashback on dining",
            "reward_unit": "CASHBACK_INR",
            "rate": "10",
            "rate_basis_amount": "100",
            "rounding_method": "PRO_RATA_2DP_DOWN",
            "exclusive_group": "cashback",
            "priority": 10,
            "cap_key": "dining_cycle",
            "posting_lag_days": 30,
            "conditions": [{"type": "MCC_IN_SET", "set_key": "restaurants"}],
            "quote": "Earn 10% cashback at restaurants with merchant category codes 5811 to 5814.",
        },
        {
            "rule_key": "everything_else",
            "description": "1% cashback on other spends",
            "reward_unit": "CASHBACK_INR",
            "rate": "1",
            "rate_basis_amount": "100",
            "rounding_method": "PRO_RATA_2DP_DOWN",
            "exclusive_group": "cashback",
            "priority": 1,
            "posting_lag_days": 30,
            "quote": "Earn 1% cashback on all other spends.",
        },
    ],
    "exclusion_rules": [
        {
            "rule_key": "excluded_spends",
            "description": "No cashback on fuel, rent and wallet loads",
            "conditions": [EXCLUDED_TYPES],
            "quote": "Fuel, rent and wallet loads do not earn cashback.",
        }
    ],
    "caps": [
        {
            "cap_key": "dining_cycle",
            "cap_amount": "1000",
            "period": "STATEMENT_CYCLE",
            "quote": "Dining cashback is limited to a maximum of ₹1,000 per statement cycle.",
        }
    ],
    "fees": [_fee("999", "200000", "Annual fee of ₹999 plus GST, waived on yearly spends of ₹2,00,000.")],
}

EVERGLADE: dict[str, Any] = {
    "points_expiry_months": 36,
    "earn_rules": [
        {
            "rule_key": "base_earn",
            "description": "Base miles",
            "reward_unit": "POINTS",
            "rate": "2",
            "rate_basis_amount": "100",
            "posting_lag_days": 7,
            "quote": "Earn 2 reward points per ₹100 spent.",
        },
        {
            "rule_key": "travel_bonus",
            "description": "Bonus points on flights and hotels",
            "reward_unit": "POINTS",
            "rate": "4",
            "rate_basis_amount": "100",
            "rate_semantics": "INCREMENTAL",
            "cap_key": "travel_month",
            "conditions": [{"type": "CATEGORY_IN", "categories": ["FLIGHTS", "HOTELS"]}],
            "quote": "Earn 4 additional reward points per ₹100 on flights and hotels.",
        },
    ],
    "exclusion_rules": [
        {
            "rule_key": "excluded_spends",
            "description": "No points on fuel, rent and wallet loads",
            "conditions": [EXCLUDED_TYPES],
            "quote": "Fuel, rent and wallet loads do not earn points.",
        }
    ],
    "caps": [
        {
            "cap_key": "travel_month",
            "cap_amount": "8000",
            "quote": "Additional travel points are capped at 8,000 points per calendar month.",
        }
    ],
    "fees": [_fee("4999", "800000", "Annual fee of ₹4,999 plus GST, waived on yearly spends of ₹8,00,000.")],
    "redemption_options": [
        {
            "option_key": "statement_credit",
            "label": "Statement credit",
            "channel": "STATEMENT_CREDIT",
            "inr_per_point": "0.20",
            "quote": "1 reward point = ₹0.20 as statement credit.",
        },
        {
            "option_key": "travel_portal",
            "label": "Flights and hotels on the bank's portal",
            "channel": "TRAVEL_PORTAL",
            "inr_per_point": "0.50",
            "quote": "1 reward point = ₹0.50 on flights and hotels booked with the bank.",
        },
        {
            "option_key": "airline_transfer",
            "label": "Transfer to airline miles",
            "channel": "AIRLINE_TRANSFER",
            "points_per_target_unit": "2",
            "target_unit_value_estimate": "0.80",
            "min_points": "2000",
            "is_upper_bound": True,
            "restrictions": "A mile is worth what your booking makes of it; ₹0.80 is our estimate",
            "quote": "2 reward points = 1 partner airline mile, minimum 2,000 points.",
        },
    ],
}

TERMS_START = date(2025, 4, 1)
AURORA_REVISION = date(2026, 7, 1)

# issuer, card, network, summary, versions as (first day, reason, summary, content)
CARDS: list[tuple[str, str, str, str, list[tuple[date, str, str, dict[str, Any]]]]] = [
    (
        "AURORA", "Voyager Gold", "VISA", "Points on everything, extra at partner shops, best used for travel",
        [
            (TERMS_START, "INITIAL", "First published terms", aurora("4", "150")),
            (AURORA_REVISION, "ISSUER_CHANGE", "Base rate changed from 4 per ₹150 to 5 per ₹200", aurora("5", "200")),
        ],
    ),
    ("BOREAL", "ClickMax", "VISA", "Accelerated points on online spends", [(TERMS_START, "INITIAL", "First published terms", BOREAL)]),
    ("COBALT", "ShopBack", "MASTERCARD", "ShopKart balance on every purchase, no annual fee", [(TERMS_START, "INITIAL", "First published terms", COBALT)]),
    ("DUNE", "DineOut", "RUPAY", "10% cashback at restaurants", [(TERMS_START, "INITIAL", "First published terms", DUNE)]),
    ("EVERGLADE", "Skyline", "MASTERCARD", "Travel card with airline transfers", [(TERMS_START, "INITIAL", "First published terms", EVERGLADE)]),
]  # fmt: skip

# Real cards appear in the catalogue without rules until somebody verifies them against the bank's terms.
UNVERIFIED_ISSUERS = [
    ("HDFC Bank", "HDFC", "https://www.hdfcbank.com"),
    ("SBI Card", "SBI", "https://www.sbicard.com"),
    ("ICICI Bank", "ICICI", "https://www.icicibank.com"),
]
UNVERIFIED_CARDS = [
    ("HDFC", "Regalia Gold", "VISA", "https://www.hdfcbank.com"),
    ("SBI", "SimplyCLICK", "VISA", "https://www.sbicard.com"),
    ("ICICI", "Amazon Pay", "VISA", "https://www.icicibank.com"),
]

REVISED_TERMS_TITLE = "Dune DineOut: revised terms (awaiting review)"
REVISED_TERMS = """DUNE BANK (FICTIONAL) - DINEOUT CREDIT CARD
Revised terms for the next financial year.

Earn 8% cashback on dining spends.
Dining cashback is capped at ₹1,200 per statement cycle.
Annual fee of ₹1,499 plus GST.
Fuel, rent and wallet loads are not eligible for cashback.
Terms may change with 30 days of notice."""

DEMO_PASSWORD = "cardmetric-demo"
DEMO_USER = ("demo@example.com", "Demo")
DEMO_ADMINS = [
    ("editor@example.com", "Demo Editor", ["EDITOR"]),
    ("reviewer@example.com", "Demo Reviewer", ["REVIEWER"]),
]
