import { describe, expect, it } from "vitest";
import { todayIST } from "@/lib/format";
import { amountProblem, compareSchema, limitKey, toCompareRequest, type CompareValues } from "./purchase";

const valid: CompareValues = {
  merchant: "ShopKart",
  category: "SMARTPHONES",
  amount: "1,45,000.50",
  product: "",
  purchase_date: todayIST(),
  channel: "ONLINE",
  payment_mode: "FULL",
  emi_months: "6",
  card_ids: ["a"],
  limits: {},
  offer_kind: "",
  offer_amount: "",
  offer_card: "",
};

describe("amounts", () => {
  it.each(["1", "24999.5", "1,45,000", "₹ 99.99"])("accepts %s", (text) =>
    expect(amountProblem(text)).toBeNull(),
  );
  it.each(["", "0", "0.50", "-5", "1e5", "12.345", "abc", "100000001"])("rejects %s", (text) =>
    expect(amountProblem(text)).toBeTruthy(),
  );
});

describe("comparison form", () => {
  it("accepts a normal purchase", () => expect(compareSchema.safeParse(valid).success).toBe(true));

  it.each([
    [{ merchant: "" }, "merchant"],
    [{ merchant: "4111 1111 1111 1111" }, "merchant"],
    [{ category: "" }, "category"],
    [{ purchase_date: "2001-01-01" }, "purchase_date"],
    [{ card_ids: [] }, "card_ids"],
    [{ offer_kind: "INSTANT_DISCOUNT" as const }, "offer_amount"],
  ])("rejects %o", (change, field) => {
    const result = compareSchema.safeParse({ ...valid, ...change });
    expect(result.error?.issues[0].path[0]).toBe(field);
  });

  it("sends plain numbers and only what was filled in", () => {
    const request = toCompareRequest({
      ...valid,
      limits: { [limitKey("a", "month")]: "4,500", [limitKey("a", "year")]: "", [limitKey("b", "x")]: "9" },
    });
    expect(request.amount).toBe("145000.50");
    expect(request.emi_months).toBeNull();
    expect(request.product).toBeNull();
    expect(request.cap_usage).toEqual([{ card_id: "a", cap_key: "month", used: "4500" }]);
    expect(request.checkout_offer).toBeNull();
  });
});
