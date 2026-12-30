import { describe, expect, it } from "vitest";
import {
  addDays,
  formatDate,
  formatINR,
  formatQuantity,
  formatRate,
  isNegative,
  isZero,
  todayIST,
} from "./format";

describe("money formatting", () => {
  it.each([
    ["0.00", "₹0"],
    ["999.50", "₹999.50"],
    ["145000.00", "₹1,45,000"],
    ["10000000.00", "₹1,00,00,000"],
    ["-150.25", "−₹150.25"],
    ["143815.94", "₹1,43,815.94"],
  ])("formats %s", (value, expected) => expect(formatINR(value)).toBe(expected));

  it("keeps precision that a JavaScript number would lose", () => {
    expect(formatINR("90071992547409.93")).toBe("₹9,00,71,99,25,47,409.93");
  });

  it("formats quantities", () => {
    expect(formatQuantity("3625.0000")).toBe("3,625");
    expect(formatQuantity("-150")).toBe("−150");
    expect(formatQuantity("0.5000")).toBe("0.5");
  });

  it("recognises zero and negative values", () => {
    expect(isZero("0.00")).toBe(true);
    expect(isZero("0.01")).toBe(false);
    expect(isNegative("-0.00")).toBe(false);
    expect(isNegative("-1")).toBe(true);
  });
});

describe("Indian calendar dates", () => {
  it("uses the date in India, not in UTC", () => {
    expect(todayIST(new Date("2026-05-14T18:40:00Z"))).toBe("2026-05-15");
  });

  it("formats and shifts dates without time zone drift", () => {
    expect(formatDate("2026-05-15")).toBe("15 May 2026");
    expect(addDays("2026-02-28", 1)).toBe("2026-03-01");
  });
});

describe("formatRate", () => {
  it("shows at least two decimals and keeps finer ones", () => {
    expect(formatRate("0.5")).toBe("₹0.50");
    expect(formatRate("0.326636")).toBe("₹0.326636");
    expect(formatRate("1")).toBe("₹1.00");
  });
});
