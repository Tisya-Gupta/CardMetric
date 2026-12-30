import { z } from "zod";
import { cleanAmount } from "./purchase";

/** An empty field or 0 means "not entered". */
export const spendProfileSchema = z.object({
  amounts: z.record(
    z.string(),
    z.string().superRefine((text, context) => {
      const value = cleanAmount(text);
      if (!value) return;
      const problem = !/^\d+(\.\d{1,2})?$/.test(value)
        ? "Use digits only, for example 6000"
        : Number(value) > 1_00_00_000
          ? "The largest amount is ₹1,00,00,000"
          : null;
      if (problem) context.addIssue({ code: "custom", message: problem });
    }),
  ),
});

export type SpendProfileValues = z.infer<typeof spendProfileSchema>;

export function toAmounts(values: SpendProfileValues): Record<string, string> {
  return Object.fromEntries(
    Object.entries(values.amounts)
      .map(([category, text]) => [category, cleanAmount(text)])
      .filter(([, amount]) => amount),
  );
}
