import { z } from "zod";
import { addDays, todayIST } from "@/lib/format";
import { safeText } from "./cards";

/** "1,45,000.50" becomes "1,45,000.50" without commas. Amounts stay strings from here to the API. */
export const cleanAmount = (text: string) => text.replace(/[,\s₹]/g, "");

const MAX_AMOUNT = 1_00_00_000;

export function amountProblem(text: string): string | null {
  const value = cleanAmount(text);
  if (!value) return "Enter an amount";
  if (!/^\d+(\.\d+)?$/.test(value)) return "Use digits only, for example 24999 or 24999.50";
  if (!/^\d+(\.\d{1,2})?$/.test(value)) return "Use at most two decimals";
  if (Number(value) < 1) return "Enter an amount of at least ₹1";
  if (Number(value) > MAX_AMOUNT) return "The largest amount is ₹1,00,00,000";
  return null;
}

function check(text: string, context: z.RefinementCtx) {
  const message = amountProblem(text);
  if (message) context.addIssue({ code: "custom", message });
}

export const amountField = z.string().superRefine(check);
export const optionalAmount = z.string().superRefine((text, context) => {
  if (cleanAmount(text)) check(text, context);
});

export const shopFields = {
  merchant: safeText(100).refine((text) => text.length >= 2, "Enter the shop or website"),
  category: z.string().min(1, "Choose a category"),
  amount: amountField,
};

export const paymentFields = {
  channel: z.enum(["ONLINE", "OFFLINE"]),
  payment_mode: z.enum(["FULL", "NO_COST_EMI"]),
  emi_months: z.enum(["3", "6", "9", "12"]),
};

export const compareSchema = z
  .object({
    ...shopFields,
    product: safeText(120),
    purchase_date: z
      .string()
      .min(1, "Choose a date")
      .refine(
        (day) => day >= addDays(todayIST(), -365) && day <= addDays(todayIST(), 90),
        "Choose a date from the past year up to 90 days ahead",
      ),
    ...paymentFields,
    card_ids: z.array(z.string()).min(1, "Choose at least one card").max(10, "Choose at most 10 cards"),
    limits: z.record(z.string(), z.string().regex(/^[\d,\s]*(\.\d{1,2})?$/, "Enter a number")),
    offer_kind: z.enum(["", "INSTANT_DISCOUNT", "POSTED_CASHBACK"]),
    offer_amount: z.string(),
    offer_card: z.string(),
  })
  .superRefine((values, context) => {
    if (!values.offer_kind) return;
    const message = amountProblem(values.offer_amount);
    if (message) context.addIssue({ code: "custom", message, path: ["offer_amount"] });
  });

export type CompareValues = z.infer<typeof compareSchema>;

export const limitKey = (cardId: string, capKey: string) => `${cardId}/${capKey}`;

/** What the API expects. A shop is sent by name: the API recognises known shops and their aliases. */
export function toCompareRequest(values: CompareValues) {
  return {
    product: values.product || null,
    merchant_name: values.merchant,
    category: values.category,
    amount: cleanAmount(values.amount),
    purchase_date: values.purchase_date,
    channel: values.channel,
    payment_mode: values.payment_mode,
    emi_months: values.payment_mode === "FULL" ? null : Number(values.emi_months),
    card_ids: values.card_ids,
    cap_usage: Object.entries(values.limits)
      .map(([key, used]) => ({ key, used: cleanAmount(used) }))
      .filter(({ key, used }) => used && values.card_ids.includes(key.split("/")[0]))
      .map(({ key, used }) => ({ card_id: key.split("/")[0], cap_key: key.split("/")[1], used })),
    checkout_offer: values.offer_kind
      ? {
          kind: values.offer_kind,
          amount: cleanAmount(values.offer_amount),
          card_id: values.offer_card || null,
        }
      : null,
  };
}
