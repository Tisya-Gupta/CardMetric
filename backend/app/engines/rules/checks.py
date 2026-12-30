from collections import Counter
from collections.abc import Iterable

from app.engines.rules.models import Condition, MccInSet, MerchantInSet, RuleContent


def _duplicates(keys: Iterable[str]) -> list[str]:
    return sorted(key for key, count in Counter(keys).items() if count > 1)


def duplicate_keys(content: RuleContent) -> list[dict[str, str]]:
    named = {
        "rules": [r.rule_key for r in content.earn_rules] + [r.rule_key for r in content.exclusion_rules],
        "caps": [c.cap_key for c in content.caps],
        "fees": [f.fee_key for f in content.fees],
        "redemption_options": [o.option_key for o in content.redemption_options],
        "test_cases": [t.case_key for t in content.test_cases],
    }
    return [
        {"where": where, "message": f"The key '{key}' is used more than once"}
        for where, keys in named.items()
        for key in _duplicates(keys)
    ]


def find_problems(content: RuleContent) -> list[dict[str, str]]:
    """Everything that stops a version from being submitted: broken references, duplicates, missing sources."""
    problems: list[dict[str, str]] = []

    def add(where: str, message: str) -> None:
        problems.append({"where": where, "message": message})

    if not content.earn_rules:
        add("earn_rules", "Add at least one earning rule")
    elif not content.test_cases:
        add("test_cases", "Add at least one test calculation worked out by hand")

    problems.extend(duplicate_keys(content))

    cap_keys = {cap.cap_key for cap in content.caps}
    earn_keys = {r.rule_key for r in content.earn_rules}

    def check_conditions(where: str, conditions: tuple[Condition, ...]) -> None:
        for condition in conditions:
            if isinstance(condition, MerchantInSet) and condition.set_key not in content.merchant_sets:
                add(where, f"Merchant list '{condition.set_key}' does not exist")
            if isinstance(condition, MccInSet) and condition.set_key not in content.mcc_sets:
                add(where, f"MCC list '{condition.set_key}' does not exist")

    for rule in content.earn_rules:
        check_conditions(rule.rule_key, rule.conditions)
        if rule.cap_key and rule.cap_key not in cap_keys:
            add(rule.rule_key, f"Cap '{rule.cap_key}' does not exist")
    for exclusion in content.exclusion_rules:
        check_conditions(exclusion.rule_key, exclusion.conditions)
        for key in exclusion.excludes_rule_keys:
            if key not in earn_keys:
                add(exclusion.rule_key, f"Excluded rule '{key}' does not exist")
    for fee in content.fees:
        check_conditions(fee.fee_key, fee.conditions)

    earns_points = any(r.reward_unit == "POINTS" for r in content.earn_rules)
    if earns_points and not content.redemption_options:
        add("redemption_options", "This card earns points, so add at least one redemption option")

    sourced = [
        *((r.rule_key, r.citation_id) for r in content.earn_rules),
        *((r.rule_key, r.citation_id) for r in content.exclusion_rules),
        *((c.cap_key, c.citation_id) for c in content.caps),
        *((f.fee_key, f.citation_id) for f in content.fees),
        *((o.option_key, o.citation_id) for o in content.redemption_options),
    ]
    for where, citation_id in sourced:
        if citation_id is None:
            add(where, "Attach a source citation")
    return problems


def citation_ids(content: RuleContent) -> set:
    groups = (
        content.earn_rules, content.exclusion_rules, content.caps, content.fees,
        content.redemption_options, content.unmodelled_terms,
    )  # fmt: skip
    return {item.citation_id for group in groups for item in group if item.citation_id}
