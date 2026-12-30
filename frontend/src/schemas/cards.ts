import { z } from "zod";

/** The API refuses these too. Checking here means a mistyped card number never leaves the browser. */
export function looksLikeCardNumber(text: string): boolean {
  for (const run of text.match(/\d(?:[ -]?\d){12,18}/g) ?? []) {
    const digits = run.replace(/\D/g, "");
    let sum = 0;
    for (let i = 0; i < digits.length; i++) {
      let digit = Number(digits[digits.length - 1 - i]);
      if (i % 2) digit = digit * 2 > 9 ? digit * 2 - 9 : digit * 2;
      sum += digit;
    }
    if (sum % 10 === 0) return true;
  }
  return false;
}

export const safeText = (max: number) =>
  z
    .string()
    .trim()
    .max(max, `Use at most ${max} characters`)
    .refine((text) => !looksLikeCardNumber(text), "Never enter a card number here");

export const cardExtrasSchema = z.object({
  nickname: safeText(40),
  statement_day: z.string().regex(/^$|^([1-9]|[12]\d|3[01])$/, "Enter a day from 1 to 31"),
});
