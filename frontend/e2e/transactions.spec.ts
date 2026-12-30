import type { Page } from "@playwright/test";
import { CARDS, expect, expectAccessible, expectFits, signIn, test } from "./support";

const daysAgo = (days: number) => new Date(Date.now() - days * 86_400_000).toISOString().slice(0, 10);
const main = (page: Page) => page.getByRole("main");

/** Records ₹3,200 at a partner shop of the Aurora card, long enough ago that all points are due. */
async function recordOld(page: Page, amount = "3200") {
  await page.goto("/purchases/new");
  await page.getByRole("radio", { name: /Voyager Gold/ }).check();
  await page.getByRole("combobox", { name: "Where did you buy it?" }).fill("style");
  await page.getByRole("option", { name: "StyleStreet (demo)" }).click();
  await page.getByLabel("Amount charged to the card").fill(amount);
  await page.getByLabel("Purchase date").fill(daysAgo(80));
  await page.getByRole("button", { name: "Save purchase" }).click();
  await expect(page.getByText("Purchase saved")).toBeVisible();
}

async function enterRewards(page: Page, points: string) {
  await page.getByRole("button", { name: /Enter actual rewards|Add another entry/ }).click();
  const dialog = page.getByRole("dialog", { name: "Actual rewards" });
  await dialog.getByLabel("Points", { exact: true }).fill(points);
  await dialog.getByLabel("Date on your statement").fill(daysAgo(40));
  await dialog.getByLabel(/not refunded and not converted/).check();
  await dialog.getByRole("button", { name: "Check my rewards" }).click();
  await expect(dialog).toBeHidden();
}

test("follows a purchase from the comparison to a matched reward @mobile", async ({ page }) => {
  await signIn(page, [CARDS.aurora, CARDS.boreal]);
  await page.goto("/purchases");
  await expect(page.getByText("No purchases recorded yet")).toBeVisible();
  await page.goto("/smart-purchase?merchant=ShopKart (demo)&amount=80000&category=SMARTPHONES&product=Phone");
  await page.getByRole("button", { name: "Compare cards" }).click();
  await page.getByRole("link", { name: "I bought this with Voyager Gold" }).click();

  await expect(page.getByRole("heading", { name: "Record a purchase" })).toBeVisible();
  await expect(page.getByLabel("Amount charged to the card")).toHaveValue("75000");
  await expect(page.getByLabel("Price before discounts")).toHaveValue("80000");
  await expect(page.getByRole("radio", { name: /Voyager Gold/ })).toBeChecked();
  await expect(page.getByRole("checkbox", { name: /₹5,000 off smartphones/ })).toBeChecked();
  await expectAccessible(page);
  await expectFits(page);
  await page.getByRole("button", { name: "Save purchase" }).dblclick();

  await expect(page.getByRole("heading", { name: "Phone at ShopKart (demo)" })).toBeVisible();
  await expect(main(page).getByText("1,875 points").first()).toBeVisible();
  await expect(page.getByText("You bought it the way you compared it.")).toBeVisible();
  await expectAccessible(page);
  await expectFits(page);

  await page.getByRole("button", { name: "Enter actual rewards" }).click();
  await page.getByLabel("Points", { exact: true }).fill("1,875");
  await page.getByRole("button", { name: "Check my rewards" }).click();
  await expect(
    page.getByRole("heading", { name: "You received what the card's terms say you should." }),
  ).toBeVisible();

  await page.goto("/purchases");
  await expect(main(page).getByRole("link", { name: /Phone at ShopKart/ })).toHaveCount(1);
  await expect(main(page).getByText("Matched").last()).toBeVisible();
  await page.getByLabel("Status").selectOption("NEEDS_INVESTIGATION");
  await expect(page.getByText("No purchase matches")).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(main(page).getByRole("link", { name: /Phone at ShopKart/ })).toBeVisible();

  // The offer works once per card, so the next comparison counts it as used.
  await page.goto("/smart-purchase?merchant=ShopKart (demo)&amount=80000&category=SMARTPHONES");
  await page.getByRole("button", { name: "Compare cards" }).click();
  await expect(page.getByRole("tabpanel").locator("ol > li").first()).toContainText("ClickMax");
});

test("asks one question, then suggests a neutral message for the bank @mobile", async ({ page }) => {
  await signIn(page, [CARDS.aurora]);
  await recordOld(page);
  await expect(page.getByText("No rewards recorded yet. Did they arrive?")).toBeVisible();
  await enterRewards(page, "250");
  await expect(page.getByRole("heading", { name: /You received 250 points/ })).toBeVisible();
  const question = page.getByRole("group", { name: /₹48,400/ });
  await expectAccessible(page);
  await expectFits(page);
  await question.getByRole("button", { name: "Not sure" }).click();
  await expect(page.getByText("You were not sure.")).toBeVisible();

  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "1 purchase to check" })).toBeVisible();
  await page.goto("/reward-verification");
  await expect(page.getByRole("heading", { name: "Needs your answer" })).toBeVisible();
  await expectAccessible(page);
  await expectFits(page);
  await main(page)
    .getByRole("link", { name: /StyleStreet/ })
    .click();

  await question.getByRole("button", { name: "No", exact: true }).click();
  await expect(page.getByText(/I expected 400 reward points, but 250 were credited/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Copy message" })).toBeVisible();
  await expectAccessible(page);
  await page.getByText("Earlier checks").click();
  await expect(page.getByText(/Needs one more detail,/).first()).toBeVisible();
});

test("handles refunds, corrections, duplicates and deletion", async ({ page }) => {
  await signIn(page, [CARDS.aurora, CARDS.cobalt]);
  await recordOld(page, "15000");
  await page.getByRole("button", { name: "Add a refund" }).click();
  const dialog = page.getByRole("dialog", { name: "Add a refund" });
  await dialog.getByLabel("Amount").fill("20000");
  await dialog.getByRole("button", { name: "Save refund" }).click();
  await expect(dialog.getByText("Only ₹15,000 of this purchase is left")).toBeVisible();
  await expectAccessible(page);
  await dialog.getByLabel("Amount").fill("5000");
  await dialog.getByRole("button", { name: "Save refund" }).click();
  await expect(page.getByText("After a refund")).toBeVisible();
  await expect(main(page).getByText("1,250 points").first()).toBeVisible();

  await enterRewards(page, "250");
  await page.getByRole("button", { name: "Add another entry" }).click();
  const entry = page.getByRole("dialog", { name: "Actual rewards" });
  await entry.getByLabel("Points", { exact: true }).fill("250");
  await entry.getByLabel("Date on your statement").fill(daysAgo(40));
  await entry.getByRole("button", { name: "Check my rewards" }).click();
  await expect(entry.getByText("You already entered the same rewards for this date")).toBeVisible();
  await entry.getByRole("button", { name: "Save it as a separate entry" }).click();
  await expect(entry).toBeHidden();
  await expect(page.getByRole("button", { name: /Delete rewards credited/ })).toHaveCount(2);
  await page
    .getByRole("button", { name: /Delete rewards credited/ })
    .first()
    .click();
  await page.getByRole("button", { name: "Delete entry" }).click();
  await expect(page.getByRole("button", { name: /Delete rewards credited/ })).toHaveCount(1);

  await page.getByRole("link", { name: "Edit" }).click();
  await page.getByRole("radio", { name: /ShopBack/ }).check();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText(/another unit/)).toBeVisible();
  await page.getByRole("radio", { name: /Voyager Gold/ }).check();
  await page.getByLabel("Amount charged to the card").fill("16000");
  await expectAccessible(page);
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("After you corrected the details")).toBeVisible();

  await page.getByRole("button", { name: "Delete", exact: true }).click();
  await page.getByRole("button", { name: "Delete purchase" }).click();
  await expect(page.getByText("No purchases recorded yet")).toBeVisible();
});
