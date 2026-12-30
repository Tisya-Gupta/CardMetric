import { describe, expect, it } from "vitest";
import { addDays, todayIST } from "@/lib/format";
import {
  recordSchema,
  rewardSchema,
  toRecordRequest,
  toRewardRequest,
  type RecordValues,
} from "./transaction";

const values: RecordValues = {
  merchant: "ShopKart", category: "FASHION", amount: "3,200", original_price: "", product: "",
  transaction_date: todayIST(), channel: "ONLINE", payment_mode: "FULL", emi_months: "6", user_card_id: "c1",
  reported_mcc: "", note: "", offer_ids: [],
}; // prettier-ignore
const problems = (change: Partial<RecordValues>) =>
  recordSchema.safeParse({ ...values, ...change }).error?.issues.map((issue) => issue.message) ?? [];

describe("recording a purchase", () => {
  it("sends plain amounts and leaves empty fields out", () => {
    expect(toRecordRequest(values)).toMatchObject({
      amount_charged: "3200", original_price: null, emi_months: null, note: null, reported_mcc: null,
    }); // prettier-ignore
  });

  it("explains what is wrong", () => {
    expect(problems({})).toEqual([]);
    expect(problems({ user_card_id: "" })).toEqual(["Choose the card you paid with"]);
    expect(problems({ transaction_date: addDays(todayIST(), 1) })).toEqual(["This date is in the future"]);
    expect(problems({ reported_mcc: "57" })).toEqual(["The code has four digits"]);
    expect(problems({ note: "4111 1111 1111 1111" })).toEqual(["Never enter a card number here"]);
  });
});

describe("entering rewards", () => {
  const reward = {
    quantity: "0", direction: "CREDITED", unit: "POINTS", credited_on: todayIST(), unchanged: true, reported_mcc: "",
  } as const; // prettier-ignore

  it("accepts zero but not an empty field", () => {
    expect(rewardSchema.safeParse(reward).success).toBe(true);
    expect(rewardSchema.safeParse({ ...reward, quantity: "" }).success).toBe(false);
    expect(rewardSchema.safeParse({ ...reward, quantity: "-5" }).success).toBe(false);
  });

  it("sends rewards taken back as a negative number", () => {
    expect(toRewardRequest({ ...reward, quantity: "1,200", direction: "TAKEN_BACK" }).quantity).toBe("-1200");
  });
});
