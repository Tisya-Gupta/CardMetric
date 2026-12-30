import { describe, expect, it } from "vitest";
import { spendProfileSchema, toAmounts } from "./spend-profile";

const problem = (text: string) =>
  spendProfileSchema.safeParse({ amounts: { DINING: text } }).error?.issues[0].message;

describe("spend profile", () => {
  it("accepts empty fields, zero and Indian digit groups", () => {
    for (const text of ["", "0", "1,20,000", "6000.50", "10000000"]) expect(problem(text)).toBeUndefined();
  });

  it("explains what is wrong", () => {
    expect(problem("abc")).toMatch(/digits only/);
    expect(problem("-5")).toMatch(/digits only/);
    expect(problem("5.123")).toMatch(/digits only/);
    expect(problem("10000001")).toMatch(/1,00,00,000/);
  });

  it("sends filled fields only, without commas", () => {
    expect(toAmounts({ amounts: { DINING: "6,000", FUEL: "", RENT: " " } })).toEqual({ DINING: "6000" });
  });
});
