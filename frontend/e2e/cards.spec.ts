import { CARDS, expect, expectAccessible, expectFits, signIn, test } from "./support";

test("search, read the terms, add, edit and remove a card @mobile", async ({ page }) => {
  await signIn(page);
  await page.goto("/cards");
  await expect(page.getByText("You have not added any cards")).toBeVisible();

  await page.getByLabel("Search cards").fill("no such card");
  await expect(page.getByText("No card matches your search")).toBeVisible();
  await page.getByRole("button", { name: "Clear search" }).click();
  await page.getByLabel("Search cards").fill("clickmax");
  const catalogue = page.getByRole("list", { name: "Card catalogue" });
  await expect(catalogue.getByRole("listitem")).toHaveCount(1);
  await expectAccessible(page);

  await page.getByRole("link", { name: "Terms of ClickMax" }).click();
  await expect(page.getByRole("heading", { name: "ClickMax", level: 1 })).toBeVisible();
  await expect(page.getByText("1 point per ₹100")).toBeVisible();
  await expect(page.getByText("A redemption fee may apply")).toBeVisible();
  await page.getByText("Source", { exact: true }).first().click();
  await expect(page.getByText("“Earn 1 reward point per ₹100 spent.”")).toBeVisible();
  await expectAccessible(page);
  await expectFits(page);

  await page.getByRole("button", { name: "Add card ClickMax" }).click();
  await page.getByLabel(/Nickname/).fill("4111 1111 1111 1111");
  await page.getByRole("dialog").getByRole("button", { name: "Add card" }).click();
  await expect(page.getByText("Never enter a card number here")).toBeVisible();
  await page.getByLabel(/Nickname/).fill("Online card");
  await page.getByLabel(/Statement day/).fill("42");
  await page.getByRole("dialog").getByRole("button", { name: "Add card" }).click();
  await expect(page.getByText("Enter a day from 1 to 31")).toBeVisible();
  await page.getByLabel(/Statement day/).fill("12");
  await expectAccessible(page);
  await page.getByRole("dialog").getByRole("button", { name: "Add card" }).click();
  await expect(page.getByText("ClickMax added")).toBeVisible();

  await page.goto("/cards");
  const mine = page.getByRole("list", { name: "Your cards" });
  await expect(mine.getByText("Online card (ClickMax)")).toBeVisible();
  await expect(mine.getByText("Statement day 12")).toBeVisible();
  await mine.getByRole("button", { name: "Edit ClickMax" }).click();
  await page.getByLabel(/Nickname/).fill("Shopping");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(mine.getByText("Shopping (ClickMax)")).toBeVisible();
  await mine.getByRole("button", { name: "Remove ClickMax" }).click();
  await page.getByRole("button", { name: "Remove card" }).click();
  await expect(page.getByText("You have not added any cards")).toBeVisible();
});

test("a real card without verified terms shows no rates", async ({ page }) => {
  await signIn(page);
  await page.goto("/cards/hdfc-regalia-gold-visa");
  await expect(page.getByText("Nobody has checked this card's reward terms")).toBeVisible();
  await expect(page.getByText(/points per/)).toHaveCount(0);
  await page.goto("/cards/unknown-card");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("We couldn't find that page");
});

test("skipping onboarding still works, and cards show the version history", async ({ page }) => {
  await signIn(page, [CARDS.aurora]);
  await page.goto("/welcome");
  await expect(page.getByText("In your cards")).toBeVisible();
  await page.getByRole("button", { name: "Skip for now" }).click();
  await expect(page).toHaveURL(/dashboard/);
  await page.goto(`/cards/${CARDS.aurora}`);
  await expect(page.getByText("Base rate changed from 4 per ₹150 to 5 per ₹200")).toBeVisible();
  await expect(page.getByText("5 points per ₹200")).toBeVisible();
});
