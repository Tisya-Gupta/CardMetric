import type { Page } from "@playwright/test";
import { CARDS, expect, expectAccessible, expectFits, signIn, test } from "./support";

const heading = (page: Page, name: string) => page.getByRole("heading", { name, exact: true });

test("compares cards, answers a question and shows the calculation @mobile", async ({ page }) => {
  await signIn(page, [CARDS.aurora, CARDS.boreal, CARDS.cobalt]);
  await page.goto("/dashboard");
  await expect(page.getByText("Your comparisons appear here")).toBeVisible();
  await page.getByRole("combobox", { name: "Where are you buying?" }).fill("shopk");
  await page.getByRole("option", { name: "ShopKart (demo)" }).click();
  await page.getByLabel("Price before discounts").fill("80,000");
  await page.getByRole("main").getByRole("button", { name: "Compare cards" }).click();

  await expect(heading(page, "What are you about to buy?")).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Where are you buying?" })).toHaveValue("ShopKart (demo)");
  await page.getByLabel("What are you buying?").selectOption("SMARTPHONES");
  await page.getByLabel("Product").fill("Phone");
  await expectAccessible(page);
  await expectFits(page);
  await page.getByRole("button", { name: "Compare cards" }).click();

  await expect(heading(page, "Phone at ShopKart (demo)")).toBeVisible();
  const first = page.getByRole("tabpanel").locator("ol > li").first();
  await expect(first).toContainText("Voyager Gold");
  await expect(first).toContainText("₹74,387.56");
  await expectAccessible(page);
  await expectFits(page);

  await page.getByRole("tab", { name: "Most rewards" }).click();
  await expect(first).toContainText("ClickMax");
  await page.getByRole("tab", { name: "Most rewards" }).press("ArrowLeft");
  await expect(page.getByRole("tab", { name: "Pay least now" })).toHaveAttribute("aria-selected", "true");
  await expect(first).toContainText("Voyager Gold");

  await first.getByRole("button", { name: "How we calculated this" }).click();
  const steps = first.getByRole("list", { name: "Calculation" });
  await expect(steps).toContainText("Taken off at checkout");
  await expect(steps).toContainText("1,875 points");
  await steps.getByText("Source for ₹5,000 off").click();
  await expect(steps).toContainText("Flat ₹5,000 instant discount");
  await first.getByText("Conditions we checked").click();
  await expect(first.getByText("Met", { exact: true }).first()).toBeVisible();
  await expectAccessible(page);
  await expectFits(page);

  await page.getByRole("region", { name: "Questions" }).getByRole("button", { name: "Yes" }).click();
  await expect(page.getByRole("tabpanel").locator("ol > li").first()).toContainText("ClickMax");
  await page.goBack();
  await expect(page.getByText("This is an earlier result")).toBeVisible();

  await page.goto("/smart-purchase/history");
  await expect(page.getByRole("main").getByRole("link", { name: /Phone at ShopKart/ })).toHaveCount(1);
  await expect(page.getByText("lowest cost with ClickMax")).toBeVisible();
  await expectAccessible(page);
});

test("a membership answer is remembered and can be forgotten", async ({ page }) => {
  await signIn(page, [CARDS.cobalt]);
  await page.goto("/smart-purchase");
  await page.getByRole("combobox", { name: "Where are you buying?" }).fill("ShopKart (demo)");
  await page.getByLabel("What are you buying?").selectOption("FASHION");
  await page.getByLabel("Price before discounts").fill("9999");
  await page.getByRole("button", { name: "Compare cards" }).click();
  await expect(page.getByText("₹299 store balance")).toBeVisible();
  await expect(page.getByRole("tab")).toHaveCount(0);
  await page.getByRole("group", { name: "Are you a ShopKart Plus member?" }).getByText("Yes").click();
  await expect(page.getByText("₹499 store balance")).toBeVisible();

  await page.goto("/settings");
  await expect(page.getByText("Shopkart plus member: Yes")).toBeVisible();
  await expectAccessible(page);
  await page.getByRole("button", { name: "Forget Shopkart plus member" }).click();
  await expect(page.getByText("Nothing yet.")).toBeVisible();
});

test("explains missing input, unknown shops and unverified cards @mobile", async ({ page }) => {
  await signIn(page, ["hdfc-regalia-gold-visa"]);
  await page.goto("/smart-purchase");
  await page.getByRole("button", { name: "Compare cards" }).click();
  await expect(page.getByText("Enter the shop or website")).toBeVisible();
  await expect(page.getByText("Enter an amount")).toBeVisible();
  await expect(page.getByText("Choose a category", { exact: true }).last()).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("combobox", { name: "Where are you buying?" }).fill("Corner Shop");
  await page.getByLabel("What are you buying?").selectOption("GROCERIES");
  await page.getByLabel("Price before discounts").fill("500");
  await page.getByText("In a shop", { exact: true }).click();
  await page.getByText("No-cost EMI", { exact: true }).click();
  await page.getByLabel("EMI months").selectOption("3");
  await page.getByText("More details").click();
  await page.getByLabel("Offer you see at checkout").selectOption("INSTANT_DISCOUNT");
  await page.getByLabel("Offer amount").fill("900");
  await page.getByRole("button", { name: "Compare cards" }).click();
  await expect(page.getByText("This is more than the price")).toBeVisible();
  await page.getByLabel("Offer amount").fill("50");
  await page.getByRole("button", { name: "Compare cards" }).click();
  await expect(page.getByText("None of these cards can be compared yet")).toBeVisible();
  await expect(page.getByText("This shop is not in our list")).toBeVisible();
  await expectAccessible(page);
  await expectFits(page);
});

test("values points and saves the preferred style @mobile", async ({ page }) => {
  await signIn(page, [CARDS.aurora]);
  await page.goto("/reward-valuation");
  await page.getByRole("button", { name: "Show the value" }).click();
  await expect(page.getByText("Enter how many points you have")).toBeVisible();
  await page.getByLabel("Points", { exact: true }).fill("3,625");
  await page.getByRole("button", { name: "Show the value" }).click();
  await expect(page.getByText("₹1,184.06").first()).toBeVisible();
  await expect(page.getByRole("list", { name: "Ways to redeem" }).getByRole("listitem")).toHaveCount(4);
  await page.getByRole("radio", { name: /Travel/ }).check();
  await page.getByRole("button", { name: "Show the value" }).click();
  await expect(page.getByText("As flights and hotels on the bank's portal")).toBeVisible();
  await page.getByRole("button", { name: "Use this style in comparisons" }).click();
  await expect(page.getByText("Saved")).toBeVisible();
  await expectAccessible(page);
  await expectFits(page);
  await page.goto("/settings");
  await expect(page.getByRole("radio", { name: /Travel/ })).toBeChecked();
});

test("a comparison belongs to one person", async ({ page, browser }) => {
  const owner = await signIn(page, [CARDS.boreal]);
  const scenario = await owner.post("/purchases/compare", {
    merchant_name: "ShopKart",
    category: "FASHION",
    amount: "1000",
    purchase_date: new Date().toISOString().slice(0, 10),
  });
  const stranger = await (await browser.newContext()).newPage();
  await signIn(stranger);
  await stranger.goto(`/smart-purchase/${scenario.id}`);
  await expect(stranger.getByRole("heading", { name: /find that page/ })).toBeVisible();
});
