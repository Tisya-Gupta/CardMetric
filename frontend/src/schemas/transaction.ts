import { z } from "zod";
import { addDays, todayIST } from "@/lib/format";
import { safeText } from "./cards";
import { amountProblem, cleanAmount, optionalAmount, paymentFields, shopFields } from "./purchase";

const pastDay = z
  .string()
  .min(1, "Choose a date")
  .refine((day) => day <= todayIST(), "This date is in the future")
  .refine((day) => day >= addDays(todayIST(), -730), "Choose a date from the past two years");

const mcc = z.string().regex(/^(\d{4})?$/, "The code has four digits");

export const recordSchema = z.object({
  ...shopFields,
  ...paymentFields,
  product: safeText(120),
  original_price: optionalAmount,
  transaction_date: pastDay,
  user_card_id: z.string().min(1, "Choose the card you paid with"),
  reported_mcc: mcc,
  note: safeText(500),
  offer_ids: z.array(z.string()),
});

export type RecordValues = z.infer<typeof recordSchema>;

export function toRecordRequest(values: RecordValues) {
  return {
    user_card_id: values.user_card_id,
    product: values.product || null,
    merchant_name: values.merchant,
    category: values.category,
    transaction_date: values.transaction_date,
    amount_charged: cleanAmount(values.amount),
    original_price: cleanAmount(values.original_price) || null,
    channel: values.channel,
    payment_mode: values.payment_mode,
    emi_months: values.payment_mode === "FULL" ? null : Number(values.emi_months),
    reported_mcc: values.reported_mcc || null,
    note: values.note || null,
    offer_ids: values.offer_ids,
  };
}

/** Rewards received: zero is allowed, because sometimes nothing arrives. */
export const rewardSchema = z.object({
  quantity: z.string().superRefine((text, context) => {
    const value = cleanAmount(text);
    const problem = !value
      ? "Enter what you received, or 0 if nothing arrived"
      : !/^\d+(\.\d{1,2})?$/.test(value)
        ? "Use digits only, for example 400"
        : Number(value) > 1_000_000
          ? "The largest number is 10,00,000"
          : null;
    if (problem) context.addIssue({ code: "custom", message: problem });
  }),
  direction: z.enum(["CREDITED", "TAKEN_BACK"]),
  unit: z.enum(["POINTS", "CASHBACK_INR", "MERCHANT_BALANCE_INR"]),
  credited_on: z
    .string()
    .min(1, "Choose a date")
    .refine((day) => day <= addDays(todayIST(), 7), "This date is in the future"),
  unchanged: z.boolean(),
  reported_mcc: mcc,
});

export type RewardValues = z.infer<typeof rewardSchema>;

export function toRewardRequest(values: RewardValues, isSeparate = false) {
  const quantity = cleanAmount(values.quantity);
  return {
    quantity: values.direction === "TAKEN_BACK" ? `-${quantity}` : quantity,
    unit: values.unit,
    credited_on: values.credited_on,
    unchanged: values.unchanged,
    reported_mcc: values.reported_mcc || null,
    is_separate: isSeparate,
  };
}

export const refundSchema = z.object({
  adjustment_type: z.enum(["REFUND", "REVERSAL", "CHARGEBACK"]),
  amount: z.string().superRefine((text, context) => {
    const problem = amountProblem(text);
    if (problem) context.addIssue({ code: "custom", message: problem });
  }),
  adjustment_date: pastDay,
});

export type RefundValues = z.infer<typeof refundSchema>;
