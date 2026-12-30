import { describe, expect, it } from "vitest";
import { fromReceipt } from "@/features/transactions/record-form";
import { fileProblem, MAX_BYTES, type Receipt } from "./use-receipts";

describe("fileProblem", () => {
  it("accepts pictures and PDFs up to 5 MB", () => {
    expect(fileProblem({ type: "image/png", size: 10 })).toBeNull();
    expect(fileProblem({ type: "application/pdf", size: MAX_BYTES })).toBeNull();
  });

  it("names the problem", () => {
    expect(fileProblem({ type: "image/gif", size: 10 })).toMatch(/not supported/);
    expect(fileProblem({ type: "image/png", size: MAX_BYTES + 1 })).toMatch(/larger than 5 MB/);
    expect(fileProblem({ type: "image/png", size: 0 })).toMatch(/empty/);
  });
});

describe("fromReceipt", () => {
  const receipt = (suggestion: Partial<Receipt["suggestion"]>) => ({ suggestion }) as Receipt;

  it("fills what was read and never chooses a card", () => {
    const values = fromReceipt(
      receipt({
        merchant_name: "StyleStreet",
        merchant: { slug: "s", name: "StyleStreet", channel: "ONLINE", default_category: "FASHION", is_demo: true },
        amount: "3200.00",
        purchase_date: "2026-12-27",
      }),
    ); // prettier-ignore
    expect(values).toMatchObject({ merchant: "StyleStreet", category: "FASHION", amount: "3200" });
    expect(values).toMatchObject({ transaction_date: "2026-12-27", channel: "ONLINE", user_card_id: "" });
  });

  it("leaves everything empty when nothing was read, even the date", () => {
    expect(fromReceipt(receipt({}))).toMatchObject({
      merchant: "",
      amount: "",
      transaction_date: "",
      channel: "OFFLINE",
    });
  });
});
