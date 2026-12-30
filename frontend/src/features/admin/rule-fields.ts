/** Describes every part of the rule language, so one editor can render all of them. */

export type FieldSpec = {
  name: string;
  label: string;
  kind: "text" | "number" | "select" | "check" | "list" | "date" | "facts";
  options?: readonly (readonly [string, string])[];
  optional?: boolean;
  hint?: string;
  initial?: unknown;
};

const text = (name: string, label: string, extra: Partial<FieldSpec> = {}): FieldSpec => ({
  name,
  label,
  kind: "text",
  ...extra,
});
const number = (name: string, label: string, extra: Partial<FieldSpec> = {}): FieldSpec => ({
  name,
  label,
  kind: "number",
  ...extra,
});
const select = (
  name: string,
  label: string,
  options: FieldSpec["options"],
  extra: Partial<FieldSpec> = {},
): FieldSpec => ({ name, label, kind: "select", options, initial: options?.[0][0], ...extra });
const check = (name: string, label: string, initial = false): FieldSpec => ({
  name,
  label,
  kind: "check",
  initial,
});
const list = (name: string, label: string, hint: string): FieldSpec => ({
  name,
  label,
  kind: "list",
  hint,
  initial: [],
});

const KEY_HINT = "Small letters, digits and _";

export const PERIODS = [
  ["CALENDAR_MONTH", "Calendar month"],
  ["STATEMENT_CYCLE", "Statement cycle"],
  ["CALENDAR_QUARTER", "Quarter"],
  ["CALENDAR_YEAR", "Calendar year"],
] as const;

export type GroupKey =
  | "earn_rules"
  | "exclusion_rules"
  | "caps"
  | "fees"
  | "redemption_options"
  | "unmodelled_terms"
  | "test_cases";

export type Group = {
  key: GroupKey;
  title: string;
  singular: string;
  itemKey: string;
  hasConditions: boolean;
  /** Worked examples and similar entries are not quoted from a document. */
  withoutSource?: boolean;
  fields: FieldSpec[];
};

export const GROUPS: Group[] = [
  {
    key: "earn_rules",
    title: "Earning rules",
    singular: "earning rule",
    itemKey: "rule_key",
    hasConditions: true,
    fields: [
      text("rule_key", "Key", { hint: KEY_HINT }),
      text("description", "Description"),
      select("reward_unit", "Earns", [
        ["POINTS", "Points"],
        ["CASHBACK_INR", "Cashback in rupees"],
        ["MERCHANT_BALANCE_INR", "Store balance in rupees"],
      ]),
      number("rate", "Reward"),
      number("rate_basis_amount", "For every ₹", { initial: "100" }),
      select("rate_semantics", "How it combines", [
        ["TOTAL", "Complete rate"],
        ["INCREMENTAL", "Added to other rules"],
      ]),
      select("rounding_method", "Rounding", [
        ["FLOOR_BLOCKS", "Only full blocks count"],
        ["PRO_RATA_FLOOR", "Exact share, rounded down"],
        ["PRO_RATA_HALF_UP", "Exact share, nearest whole"],
        ["PRO_RATA_2DP_DOWN", "Exact share, two decimals"],
      ]),
      select("reward_base", "Calculated on", [
        ["CHARGED_AMOUNT", "Amount charged"],
        ["PRE_DISCOUNT_AMOUNT", "Price before discounts"],
      ]),
      number("min_txn_amount", "Minimum purchase ₹", { optional: true }),
      number("per_txn_cap", "Limit per purchase", { optional: true }),
      text("cap_key", "Limit key", { optional: true, hint: "Key of an entry under Limits" }),
      text("exclusive_group", "Competing group", {
        optional: true,
        hint: "Only the best rule of a group applies",
      }),
      number("priority", "Priority in the group", { initial: "0" }),
      number("posting_lag_days", "Days until rewards post", { initial: "45" }),
      select("refund_method", "After a partial refund", [
        ["RECOMPUTE_NET", "Recalculate on the remaining amount"],
        ["PRO_RATA", "Take back a share"],
        ["FULL_REVERSAL", "Take back everything"],
      ]),
    ],
  },
  {
    key: "exclusion_rules",
    title: "Exclusions",
    singular: "exclusion",
    itemKey: "rule_key",
    hasConditions: true,
    fields: [
      text("rule_key", "Key", { hint: KEY_HINT }),
      text("description", "Description"),
      list("excludes_rule_keys", "Excluded rules", "Rule keys separated by commas. Empty means every rule"),
    ],
  },
  {
    key: "caps",
    title: "Limits",
    singular: "limit",
    itemKey: "cap_key",
    hasConditions: false,
    fields: [
      text("cap_key", "Key", { hint: KEY_HINT }),
      select("cap_unit", "Limits the", [
        ["REWARD", "Reward earned"],
        ["SPEND_INR", "Spending that earns"],
      ]),
      number("cap_amount", "Amount"),
      select("period", "Every", PERIODS),
      text("interpretation_note", "Interpretation note", { optional: true, initial: "" }),
    ],
  },
  {
    key: "fees",
    title: "Fees",
    singular: "fee",
    itemKey: "fee_key",
    hasConditions: true,
    fields: [
      text("fee_key", "Key", { hint: KEY_HINT }),
      select("fee_type", "Type", [
        ["ANNUAL", "Annual fee ₹"],
        ["JOINING", "Joining fee ₹"],
        ["TXN_PERCENT", "Percent of the transaction"],
        ["TXN_FLAT", "Flat ₹ per transaction"],
        ["EMI_PROCESSING", "EMI processing fee ₹"],
        ["EMI_INTEREST_APR", "EMI interest, % a year"],
      ]),
      number("amount", "Amount"),
      check("gst_applicable", "GST is added", true),
      number("waiver_annual_spend", "Waived at yearly spend ₹", { optional: true }),
    ],
  },
  {
    key: "redemption_options",
    title: "Redemption options",
    singular: "redemption option",
    itemKey: "option_key",
    hasConditions: false,
    fields: [
      text("option_key", "Key", { hint: KEY_HINT }),
      text("label", "Name"),
      select("channel", "Channel", [
        ["STATEMENT_CREDIT", "Statement credit"],
        ["VOUCHER", "Voucher"],
        ["PRODUCT_CATALOGUE", "Product catalogue"],
        ["TRAVEL_PORTAL", "Travel portal"],
        ["AIRLINE_TRANSFER", "Airline transfer"],
        ["HOTEL_TRANSFER", "Hotel transfer"],
      ]),
      number("inr_per_point", "₹ per point", { optional: true, hint: "Leave empty for transfers" }),
      number("points_per_target_unit", "Points per mile", { optional: true, hint: "Transfers only" }),
      number("target_unit_value_estimate", "Estimated ₹ per mile", {
        optional: true,
        hint: "Transfers only",
      }),
      number("min_points", "Minimum points", { optional: true }),
      number("redemption_fee", "Redemption fee ₹", { initial: "0" }),
      check("fee_gst_applicable", "GST is added to the fee", true),
      number("monthly_cap_points", "Points per month", { optional: true }),
      number("max_share_of_booking", "Share of the booking", { optional: true, hint: "0.7 means 70%" }),
      check("is_upper_bound", "The document says “up to”"),
      check("has_conflicting_sources", "Official documents disagree"),
      select("availability", "Availability", [
        ["AVAILABLE", "Available"],
        ["LIMITED", "Limited"],
        ["SUSPENDED", "Suspended"],
      ]),
      text("restrictions", "Restrictions", { optional: true, initial: "" }),
    ],
  },
  {
    key: "unmodelled_terms",
    title: "Terms that can't be calculated",
    singular: "term",
    itemKey: "description",
    hasConditions: false,
    fields: [
      text("description", "Description"),
      select("impact", "Effect on rewards", [
        ["UNKNOWN", "Unknown"],
        ["MAY_INCREASE", "May increase them"],
        ["MAY_DECREASE", "May reduce them"],
      ]),
    ],
  },
  {
    key: "test_cases",
    title: "Test calculations",
    singular: "test calculation",
    itemKey: "case_key",
    hasConditions: false,
    withoutSource: true,
    fields: [
      text("case_key", "Key", { hint: KEY_HINT }),
      text("description", "Description"),
      number("amount", "Purchase ₹"),
      number("expected_points", "Points you expect", { initial: "0" }),
      number("expected_cashback", "Rupees you expect", { initial: "0", hint: "Cashback or store balance" }),
      text("merchant_slug", "Merchant slug", { optional: true }),
      text("category", "Category", { initial: "OTHER" }),
      select("channel", "Bought", [
        ["ONLINE", "Online"],
        ["OFFLINE", "In a shop"],
      ]),
      select("txn_type", "Type of spend", [
        ["PURCHASE", "Purchase"],
        ["WALLET_LOAD", "Wallet load"],
        ["RENT", "Rent"],
        ["FUEL", "Fuel"],
        ["GIFT_CARD", "Gift card"],
      ]),
      select("payment_mode", "Payment", [
        ["FULL", "Full payment"],
        ["NO_COST_EMI", "No-cost EMI"],
        ["STANDARD_EMI", "Standard EMI"],
      ]),
      text("mcc", "Category code of the shop", { optional: true, hint: "Four digits" }),
      {
        name: "facts",
        label: "User answers",
        kind: "facts",
        optional: true,
        hint: "For example SHOPKART_PLUS_MEMBER=yes",
      },
    ],
  },
];

const BASIS = [
  ["PRE_DISCOUNT", "Price before discounts"],
  ["CHARGED", "Amount charged"],
] as const;

export const CONDITIONS: Record<string, { label: string; fields: FieldSpec[] }> = {
  MERCHANT_IN_SET: { label: "Merchant is in a list", fields: [text("set_key", "List key")] },
  MCC_IN_SET: { label: "Category code is in a list", fields: [text("set_key", "List key")] },
  CATEGORY_IN: {
    label: "Category is",
    fields: [list("categories", "Categories", "For example DINING, FLIGHTS")],
  },
  CHANNEL_IN: { label: "Bought", fields: [list("channels", "Channels", "ONLINE, OFFLINE")] },
  TXN_TYPE_IN: {
    label: "Type of spend is",
    fields: [list("types", "Types", "PURCHASE, WALLET_LOAD, RENT, FUEL, GIFT_CARD")],
  },
  PAYMENT_MODE_IN: {
    label: "Payment mode is",
    fields: [list("modes", "Modes", "FULL, NO_COST_EMI, STANDARD_EMI")],
  },
  AMOUNT_AT_LEAST: {
    label: "Amount is at least",
    fields: [number("amount", "Amount ₹"), select("basis", "Compared with", BASIS)],
  },
  AMOUNT_AT_MOST: {
    label: "Amount is at most",
    fields: [number("amount", "Amount ₹"), select("basis", "Compared with", BASIS)],
  },
  DATE_WITHIN: {
    label: "Date is between",
    fields: [
      { name: "first_day", label: "First day", kind: "date" },
      { name: "last_day", label: "Last day", kind: "date" },
    ],
  },
  DAY_OF_WEEK_IN: {
    label: "Day of the week is",
    fields: [list("days", "Days", "MON, TUE, WED, THU, FRI, SAT, SUN")],
  },
  USER_FACT_EQUALS: {
    label: "User says",
    fields: [
      text("fact", "Fact code", { hint: "For example SHOPKART_PLUS_MEMBER" }),
      text("question", "Question to ask"),
      check("value", "The answer must be yes", true),
    ],
  },
  ISSUER_IN: { label: "Card is from", fields: [list("issuers", "Issuer codes", "For example AURORA")] },
  CARD_IN: {
    label: "Card is",
    fields: [list("cards", "Card slugs", "For example aurora-voyager-gold-visa")],
  },
  NETWORK_IN: { label: "Network is", fields: [list("networks", "Networks", "VISA, MASTERCARD, RUPAY")] },
  EMI_TENURE_IN: { label: "EMI tenure is", fields: [list("months", "Months", "For example 3, 6, 9")] },
};

/** An offer is edited with the same form as a rule. Shops are filled in when the form opens. */
export const offerGroup = (shops: (readonly [string, string])[]) => ({
  singular: "offer",
  hasConditions: true,
  fields: [
    text("title", "Title", { hint: "What people see, for example ₹2,000 off with Aurora cards" }),
    select("merchant_slug", "Shop", [["", "Every shop"], ...shops], { optional: true, initial: "" }),
    select("offer_type", "Benefit", [
      ["INSTANT_DISCOUNT", "Discount at checkout"],
      ["POSTED_CASHBACK", "Cashback later"],
    ]),
    select("value_type", "Value is", [
      ["FLAT", "Rupees"],
      ["PERCENT", "Percent of the amount"],
    ]),
    number("value", "Value"),
    number("max_benefit", "Largest benefit ₹", { optional: true }),
    { name: "first_day", label: "First day", kind: "date" } as FieldSpec,
    { name: "last_day", label: "Last day", kind: "date" } as FieldSpec,
    select("card_rewards_policy", "Card rewards", [
      ["REWARDS_ON_NET", "On the amount after discount"],
      ["REWARDS_ON_GROSS", "On the full price"],
      ["NO_CARD_REWARDS", "None with this offer"],
    ]),
    number("posting_lag_days", "Days until cashback posts", { initial: "60" }),
    check("once_per_card", "Can be used once per card"),
  ],
});

export type Values = Record<string, unknown>;

/** User answers are typed as FACT=yes and stored as true or false. */
export function parseFacts(value: unknown): Record<string, boolean> {
  if (value && typeof value === "object") return value as Record<string, boolean>;
  const pairs = String(value ?? "")
    .split(",")
    .map((item) => item.split("=").map((part) => part.trim()))
    .filter(([key]) => key);
  return Object.fromEntries(
    pairs.map(([key, answer = "yes"]) => [key.toUpperCase(), /^(yes|true)$/i.test(answer)]),
  );
}

export const factsText = (value: unknown): string =>
  typeof value === "string"
    ? value
    : Object.entries(parseFacts(value))
        .map(([key, answer]) => `${key}=${answer ? "yes" : "no"}`)
        .join(", ");

export function emptyItem(fields: FieldSpec[]): Values {
  return Object.fromEntries(
    fields.map((field) => [field.name, field.initial ?? (field.kind === "check" ? false : "")]),
  );
}

/** What the form holds, turned into what the API expects: empty optional fields are left out. */
export function toPayload(fields: FieldSpec[], values: Values): Values {
  const result: Values = {};
  for (const field of fields) {
    const value = values[field.name];
    if (field.kind === "facts") {
      result[field.name] = parseFacts(value);
    } else if (field.kind === "list") {
      const items = Array.isArray(value) ? value : String(value ?? "").split(",");
      result[field.name] = items.map((item) => String(item).trim()).filter(Boolean);
    } else if (value !== "" && value !== null && value !== undefined) {
      result[field.name] = typeof value === "string" ? value.trim() : value;
    }
  }
  return result;
}

/** One line that says what an item contains. */
export function summarise(fields: FieldSpec[], values: Values): string {
  return fields
    .slice(1)
    .filter(({ name, kind }) => {
      const value = values[name];
      if (kind === "check") return value === true;
      if (kind === "facts") return factsText(value) !== "";
      return (
        value !== null && value !== undefined && value !== "" && !(Array.isArray(value) && !value.length)
      );
    })
    .map(({ name, label, options, kind }) => {
      const value = values[name];
      if (kind === "check") return label;
      if (kind === "facts") return `${label}: ${factsText(value)}`;
      const shown =
        options?.find(([key]) => key === value)?.[1] ?? (Array.isArray(value) ? value.join(", ") : value);
      return `${label}: ${shown}`;
    })
    .join(" · ");
}
