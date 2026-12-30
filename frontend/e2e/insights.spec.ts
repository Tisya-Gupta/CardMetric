import type { Page } from "@playwright/test";
import { CARDS, expect, expectAccessible, expectFits, HEADERS, signIn, test } from "./support";

const main = (page: Page) => page.getByRole("main");
const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());

async function enterSpending(page: Page, amounts: Record<string, string>) {
  await page.getByRole("button", { name: /(Enter|Edit) monthly spending/ }).click();
  const dialog = page.getByRole("dialog", { name: "Monthly spending" });
  for (const [label, amount] of Object.entries(amounts)) {
    await dialog.getByLabel(label, { exact: true }).fill(amount);
  }
  await dialog.getByRole("button", { name: "Save monthly spending" }).click();
  return dialog;
}

test("shows insights from recorded and usual spending @mobile", async ({ page }) => {
  const user = await signIn(page, [CARDS.aurora, CARDS.cobalt]);
  await page.goto("/portfolio-insights");
  await expect(page.getByText("Not enough data yet")).toBeVisible();
  await expectAccessible(page);

  const dialog = await enterSpending(page, { Dining: "abc" });
  await expect(dialog.getByText(/Use digits only/)).toBeVisible();
  await expectAccessible(page);
  await dialog.getByLabel("Dining", { exact: true }).fill("6,000");
  await dialog.getByRole("button", { name: "Save monthly spending" }).click();
  await expect(dialog).toBeHidden();
  const coverage = page.getByRole("region", { name: "Best card for each category" });
  await expect(coverage.getByRole("row", { name: /Dining/ })).toContainText("₹36,000");
  await expect(page.getByText(/This is not your complete spending/)).toBeVisible();

  const cards = await (await page.request.get("/api/v1/cards")).json();
  const aurora = cards.find((item: { card: { slug: string } }) => item.card.slug === CARDS.aurora).id;
  await user.post("/transactions", {
    client_key: crypto.randomUUID(),
    user_card_id: aurora,
    merchant_name: "ShopKart (demo)",
    category: "ELECTRONICS",
    transaction_date: today(),
    amount_charged: "42000",
  });
  await page.reload();
  await expect(page.getByText(/more on 1 of 1 purchase/)).toBeVisible();
  await page.getByText("3 months", { exact: true }).click();
  await expect(coverage.getByRole("row", { name: /Dining/ })).toContainText("₹18,000");
  await expectAccessible(page);
  await expectFits(page);
  await main(page)
    .getByRole("link", { name: /ShopKart/ })
    .click();
  await expect(page.getByRole("heading", { name: "ShopKart (demo)" })).toBeVisible();
});

test("suggests a card, saves, dismisses and brings it back @mobile", async ({ page }) => {
  await signIn(page, [CARDS.aurora]);
  await page.goto("/card-advisor");
  await expect(page.getByText("No insights yet")).toBeVisible();
  await page.getByRole("button", { name: "Refresh analysis" }).click();
  await expect(page.getByText(/There is not enough data yet/)).toBeVisible();
  await page.getByRole("link", { name: "Enter monthly spending" }).click();
  await expect(await enterSpending(page, { Dining: "10000" })).toBeHidden();

  await page.goto("/card-advisor");
  await page.getByRole("button", { name: "Refresh analysis" }).click();
  await expect(page.getByText("Analysis finished")).toBeVisible();
  await expectAccessible(page);
  await expectFits(page);
  await main(page)
    .getByRole("link", { name: /DineOut could add about/ })
    .click();
  await expect(page.getByRole("heading", { name: /DineOut could add about/ })).toBeVisible();
  // ₹12,000 cashback, less 250 points a month at Aurora, less ₹1,178.82 fee.
  await expect(main(page).getByText("₹12,000").first()).toBeVisible();
  await expect(main(page).getByText("− ₹1,178.82")).toBeVisible();
  await expect(page.getByRole("link", { name: /Open official page/ })).toHaveAttribute("target", "_blank");
  await expectAccessible(page);
  await expectFits(page);

  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(main(page).getByText("Saved", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Dismiss" }).click();
  await page.getByLabel("Reason").fill("I rarely eat out");
  await page.getByRole("button", { name: "Dismiss insight" }).click();
  await expect(page.getByText("Your reason: I rarely eat out")).toBeVisible();
  await page.getByRole("link", { name: "All insights" }).click();
  await expect(page.getByText("No insights yet")).toBeVisible();
  await page.getByRole("button", { name: "Show dismissed (1)" }).click();
  await main(page)
    .getByRole("link", { name: /DineOut/ })
    .click();
  await page.getByRole("button", { name: "Bring back" }).click();
  await expect(main(page).getByText("Saved", { exact: true })).toBeVisible();

  await page.goto("/card-advisor");
  await page.getByRole("button", { name: "Refresh analysis" }).click();
  await expect(page.getByText(/Nothing changed since your analysis/)).toBeVisible();
});

test("says so when no other card is needed", async ({ page }) => {
  await signIn(page, [CARDS.dune]);
  await page.request.put("/api/v1/portfolio/spend-profile", {
    data: { amounts: { DINING: "5000" } },
    headers: HEADERS,
  });
  await page.goto("/card-advisor");
  await page.getByRole("button", { name: "Refresh analysis" }).click();
  const insight = main(page).getByRole("link", { name: /You already have sufficient cards/ });
  await expect(insight).toContainText("Another credit card may not provide meaningful additional benefits.");
  await insight.click();
  await expect(page.getByRole("heading", { name: "Why nothing qualified" })).toBeVisible();
  await expectAccessible(page);
  await page.goto("/card-advisor/00000000-0000-0000-0000-000000000000");
  await expect(page.getByRole("heading", { name: /not found|find/i })).toBeVisible();
});
