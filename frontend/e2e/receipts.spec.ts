import { readFile } from "node:fs/promises";
import type { Page } from "@playwright/test";
import { CARDS, expect, expectAccessible, expectFits, signIn, test } from "./support";

const main = (page: Page) => page.getByRole("main");
const daysAgo = (days: number) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(Date.now() - days * 86_400_000);

/** A real picture of a receipt, so the test also covers reading the text. */
async function receiptPicture(page: Page, lines: string[]): Promise<Buffer> {
  const paper = await page.context().newPage();
  await paper.setViewportSize({ width: 700, height: 90 * lines.length + 80 });
  const rows = lines.map((line) => `<p style="margin:0 0 40px">${line}</p>`).join("");
  await paper.setContent(`<body style="margin:40px;font:36px Arial;white-space:pre;background:#fff">${rows}`);
  const picture = await paper.screenshot();
  await paper.close();
  return picture;
}

test("turns a photo of a receipt into a purchase @mobile", async ({ page }) => {
  await signIn(page, [CARDS.aurora, CARDS.boreal]);
  const [year, month, day] = daysAgo(4).split("-");
  const picture = await receiptPicture(page, [
    "StyleStreet", `Date: ${day}/${month}/${year}`, "Item", "Blue Shirt", "Sub Total   3,400.00", "Grand Total   3,200.00",
  ]); // prettier-ignore

  await page.goto("/purchases");
  await page.getByRole("link", { name: "Upload receipt" }).click();
  await expect(page.getByText("No receipts waiting.")).toBeVisible();
  await expectAccessible(page);
  await expectFits(page);
  const input = page.locator("input[type=file]");
  await input.setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hello") });
  await expect(page.getByText(/This file type is not supported/)).toBeVisible();
  // A wrong file with a harmless name is recognised by its content.
  await input.setInputFiles({ name: "a.png", mimeType: "image/png", buffer: Buffer.from("<html>") });
  await expect(page.getByText(/This file type is not supported/)).toBeVisible();
  await input.setInputFiles({ name: "receipt.png", mimeType: "image/png", buffer: picture });

  await expect(page.getByRole("heading", { name: "Check your receipt" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("img", { name: /Uploaded receipt/ })).toBeVisible();
  await expect(page.getByLabel("Where did you buy it?")).toHaveValue("StyleStreet (demo)");
  await expect(page.getByLabel("Amount charged to the card")).toHaveValue("3200");
  await expect(page.getByLabel("Purchase date")).toHaveValue(daysAgo(4));
  await expect(page.getByLabel("What did you buy?")).toHaveValue("FASHION");
  await expect(page.getByLabel(/^Product/)).toHaveValue(/Blue ?Shirt/);
  for (const card of await page.getByRole("radio", { name: /Voyager Gold|ClickMax/ }).all()) {
    await expect(card).not.toBeChecked();
  }
  await expectAccessible(page);
  await expectFits(page);
  const address = page.url();

  await page.getByRole("button", { name: "Confirm purchase" }).click();
  await expect(page.getByText("Choose the card you paid with")).toBeVisible();
  await page.getByRole("radio", { name: /Voyager Gold/ }).check();
  await page.getByLabel("Amount charged to the card").fill("3000");
  await page.getByRole("button", { name: "Confirm purchase" }).dblclick();
  await expect(page.getByRole("heading", { name: /StyleStreet/ })).toBeVisible();
  await expect(main(page).getByText("₹3,000").first()).toBeVisible();
  await page.goto("/purchases");
  await expect(main(page).getByRole("link", { name: /StyleStreet/ })).toHaveCount(1);
  await page.goto(address);
  await expect(page.getByText("This receipt is already a purchase")).toBeVisible();
});

test("an unreadable picture can be typed in or discarded", async ({ page }) => {
  await signIn(page, [CARDS.aurora]);
  await page.goto("/receipts");
  const blank = await receiptPicture(page, [""]);
  await page
    .locator("input[type=file]")
    .setInputFiles({ name: "blank.png", mimeType: "image/png", buffer: blank });
  await expect(page.getByText("We couldn't read this receipt")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByLabel("Amount charged to the card")).toHaveValue("");
  await expectAccessible(page);
  await page.goto("/receipts");
  await main(page)
    .getByRole("link", { name: /Uploaded/ })
    .click();
  await page.getByRole("button", { name: "Discard" }).click();
  await page.getByRole("button", { name: "Discard receipt" }).click();
  await expect(page.getByText("No receipts waiting.")).toBeVisible();
});

test("recognises a shopping link without opening it @mobile", async ({ page }) => {
  await signIn(page, [CARDS.aurora]);
  const outside: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("shopkart.example")) outside.push(request.url());
  });
  await page.goto("/smart-purchase");
  const link = page.getByLabel(/^Shopping link/);
  await link.fill("not a link");
  await page.getByRole("button", { name: "Use link" }).click();
  await expect(page.getByText(/Enter a web address/)).toBeVisible();
  await link.fill("https://www.shopkart.example/nova-phone-12/p/9?price=1");
  await link.press("Enter");
  await expect(page.getByText(/Recognised ShopKart \(demo\)/)).toBeVisible();
  await expect(page.getByLabel("Where are you buying?")).toHaveValue("ShopKart (demo)");
  await expect(page.getByLabel(/^Product/)).toHaveValue("Nova Phone 12");
  await expect(page.getByLabel("Price before discounts")).toHaveValue("");
  await expectAccessible(page);
  await expectFits(page);
  await link.fill("https://corner.shop.in/blue-kettle");
  await page.getByRole("button", { name: "Use link" }).click();
  await expect(page.getByText(/We don't know the shop behind corner.shop.in/)).toBeVisible();
  expect(outside).toEqual([]);
  await page.getByRole("button", { name: "Clear" }).click();
  await expect(link).toHaveValue("");
});

test("downloads everything stored about the user", async ({ page }) => {
  const { email } = await signIn(page, [CARDS.aurora]);
  await page.goto("/settings");
  const started = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download my data" }).click();
  const file = await started;
  expect(file.suggestedFilename()).toBe("cardmetric-data.json");
  const data = JSON.parse(await readFile(await file.path(), "utf8"));
  expect(data.profile.email).toBe(email);
  expect(data.cards).toHaveLength(1);
});
