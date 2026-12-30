import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { changeLink, Results } from "./results";
import type { Option, Scenario } from "./use-purchases";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const option = (id: string, name: string, cost: string, change: Partial<Option> = {}): Option => ({
  id,
  user_card_id: `held-${id}`,
  card: { slug: id, name, issuer: "Bank", issuer_code: "BANK", network: "VISA", is_demo: false },
  confidence: "HIGH",
  is_uncertain: false,
  offers: [],
  published_offers: [],
  amount_payable: "1000.00",
  instant_discount: "0.00",
  amount_after_discount: "1000.00",
  card_fees: "0.00",
  emi_extra: "0.00",
  points: "0",
  points_value: "0.00",
  points_valued_as: null,
  cashback: "10.00",
  store_balance: "0.00",
  posted_offers: "0.00",
  reward_value: "10.00",
  effective_cost: cost,
  effective_cost_low: cost,
  effective_cost_high: cost,
  assumptions: [],
  notes: [],
  rejected_offers: [],
  ...change,
});

function scenario(options: Option[], change: Partial<Scenario> = {}, close = false): Scenario {
  const ranking = { option_ids: options.map((o) => o.id), practically_equal: close };
  return {
    id: "s1", created_at: "2026-12-30T10:00:00Z", product: null, merchant_slug: "shopkart",
    merchant_name: "ShopKart", category: "FASHION", category_label: "Fashion", amount: "1000.00",
    purchase_date: "2026-12-30", channel: "ONLINE", payment_mode: "FULL", emi_months: null, options,
    not_compared: [], questions: [], verified_offers_found: 1, valuation_profile: "PRACTICAL", is_latest: true,
    rankings: {
      lowest_effective_cost: ranking,
      lowest_payable: ranking,
      highest_reward: { option_ids: [...ranking.option_ids].reverse(), practically_equal: false },
    },
    ...change,
  }; // prettier-ignore
}

function show(data: Scenario) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <Results scenario={data} />
    </QueryClientProvider>,
  );
}

beforeEach(() => push.mockClear());

describe("comparison results", () => {
  const two = [option("a", "Alpha", "900.00"), option("b", "Beta", "990.00")];

  it("labels the first card with the ranking it wins, and re-orders per ranking", async () => {
    show(scenario(two));
    const names = () => screen.getAllByRole("heading", { level: 3 }).map((node) => node.textContent);
    expect(names()).toEqual(["Alpha", "Beta"]);
    await userEvent.click(screen.getByRole("tab", { name: "Most rewards" }));
    expect(names()).toEqual(["Beta", "Alpha"]);
    expect(within(screen.getAllByRole("listitem")[0]).getByText("Highest reward value")).toBeVisible();
  });

  it("does not name a winner when two cards are practically equal", () => {
    show(scenario(two, {}, true));
    expect(screen.getByText("Practically equal")).toBeVisible();
    const items = screen.getAllByRole("heading", { level: 3 });
    expect(items[0].parentElement).not.toHaveTextContent("Lowest effective cost");
  });

  it("uses no ranking words for a single card", () => {
    show(scenario([two[0]]));
    expect(screen.queryByRole("tab")).toBeNull();
    expect(screen.queryByText("Lowest effective cost")).toBeNull();
  });

  it("asks the question that changes the answer and opens the new result", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ...scenario(two), id: "s2" }), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetcher);
    const key = "FACT:PLUS_MEMBER";
    const question = { key, text: "Are you a member?", if_answer: true, winner_becomes: "Beta" };
    show(scenario(two, { questions: [question] }));
    expect(screen.getByText("If yes, Beta becomes the cheapest choice.")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Yes" }));
    await vi.waitFor(() => expect(push).toHaveBeenCalledWith("/smart-purchase/s2"));
    expect(JSON.parse(fetcher.mock.calls[0][1].body)).toEqual({ answers: { [key]: true } });
    vi.unstubAllGlobals();
  });

  it("explains when no card can be compared", () => {
    const card = two[0].card;
    show(scenario([], { not_compared: [{ card, reason: "Not verified yet." }] }));
    expect(screen.getByText("None of these cards can be compared yet")).toBeVisible();
    expect(screen.getByText("Not verified yet.")).toBeVisible();
  });

  it("carries the purchase back into the form", () => {
    const link = changeLink(scenario([], { payment_mode: "NO_COST_EMI", emi_months: 6 }));
    expect(link).toContain("merchant=ShopKart&amount=1000&category=FASHION");
    expect(link).toContain("mode=NO_COST_EMI&months=6");
  });
});
