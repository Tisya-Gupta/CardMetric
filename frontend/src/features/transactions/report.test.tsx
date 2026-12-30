import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ReportPanel } from "./report";
import type { Report, Transaction } from "./use-transactions";

const report: Report = {
  id: "r1", transaction_id: "t1", created_at: "2026-12-30T10:00:00Z", status: "INSUFFICIENT_INFORMATION",
  group: "NEEDS_ANSWER", is_overdue: false, confidence: "PROBABLE", causes: ["CAP_REACHED_POSSIBLE"], unit: "POINTS",
  headline: "You received 250 points; we expected 400 points.", expected: "400", actual: "250", difference: "-150",
  explanations: ["The limit may have been used."], checked: ["rounding", "EMI conversion"], missing: [],
  questions: [{ key: "CAP_REACHED:month", text: "Did you spend ₹48,400 before?", reply: null }], bank_message: null,
}; // prettier-ignore

function show(change: Partial<Report> = {}) {
  const item = {
    id: "t1", report: { ...report, ...change }, prediction: { post_by: "2027-01-24" }, actual_rewards: [{}],
  } as unknown as Transaction; // prettier-ignore
  const onEnter = vi.fn();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ReportPanel item={item} onEnter={onEnter} />
    </QueryClientProvider>,
  );
  return onEnter;
}

afterEach(() => vi.unstubAllGlobals());

describe("ReportPanel", () => {
  it("shows the difference and sends the chosen answer", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "t1" }), { status: 201 }));
    vi.stubGlobal("fetch", fetcher);
    show();
    expect(screen.getByText("−150 points")).toBeInTheDocument();
    expect(screen.getByText("The likely reason")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Not sure" }));
    const [url, options] = fetcher.mock.calls[0];
    expect(url).toBe("/api/v1/reconciliations/r1/answers");
    expect(JSON.parse(options.body)).toEqual({ answers: { "CAP_REACHED:month": "NOT_SURE" } });
  });

  it("offers a neutral message for the bank", () => {
    show({
      status: "NEEDS_INVESTIGATION",
      group: "ASK_BANK",
      questions: [],
      bank_message: "Could you explain?",
    });
    expect(screen.getByText("Needs investigation")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Copy message" })).toBeInTheDocument();
  });

  it("does not ask for rewards of a refunded purchase", async () => {
    show({
      status: "INVALIDATED_BY_REFUND",
      group: "CHECKED",
      questions: [],
      actual: null,
      explanations: [],
    });
    expect(screen.queryByRole("button", { name: /entry/ })).not.toBeInTheDocument();
  });

  it("asks whether late rewards arrived", async () => {
    const onEnter = show({
      status: "AWAITING_REWARDS", group: "OVERDUE", is_overdue: true, questions: [], actual: null, explanations: [],
    }); // prettier-ignore
    expect(screen.getByText("They were expected by 24 Jan 2027.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Add another entry" }));
    expect(onEnter).toHaveBeenCalled();
  });
});
