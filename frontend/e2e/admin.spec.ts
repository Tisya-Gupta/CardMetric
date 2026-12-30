import type { Browser, Page } from "@playwright/test";
import { DEMO_PASSWORD, expect, expectAccessible, expectFits, signIn, test } from "./support";

async function adminPage(browser: Browser, email: string): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await page.goto("/admin/login");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(DEMO_PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  return page;
}

test("an editor drafts rules from a document and a second person publishes them", async ({ browser }) => {
  const id = Date.now().toString(36);
  const code = `T${id.toUpperCase()}`;
  const editor = await adminPage(browser, "editor@example.com");
  await expectAccessible(editor);

  await editor.getByRole("link", { name: "Issuers" }).click();
  await editor.getByRole("button", { name: "Add issuer" }).click();
  await editor.getByLabel("Name").fill(`Trial Bank ${id}`);
  await editor.getByLabel("Short code").fill(code);
  await editor.getByRole("dialog").getByRole("button", { name: "Add issuer" }).click();
  await expect(editor.getByRole("cell", { name: `Trial Bank ${id}` })).toBeVisible();

  await editor.getByRole("link", { name: "Sources" }).click();
  await editor.getByRole("button", { name: "Add document" }).click();
  await editor.getByLabel("Title").fill(`Trial terms ${id}`);
  await editor.getByLabel("Official address").fill("https://trial-bank.example/terms");
  await editor.getByLabel("Format").selectOption("text");
  await editor
    .getByLabel("Text", { exact: true })
    .fill(`Trial ${id}.\nEarn 2% cashback on every purchase.\n\nAnnual fee of ₹300 plus GST.`);
  await editor.getByRole("dialog").getByRole("button", { name: "Add document" }).click();
  await editor.getByRole("button", { name: "Find rules" }).click();
  await expect(editor.getByText("“Earn 2% cashback on every purchase.”")).toBeVisible();
  await expectAccessible(editor);
  const sourceUrl = editor.url();

  await editor.getByRole("link", { name: "Cards", exact: true }).click();
  await editor.getByRole("button", { name: "Add card" }).click();
  await editor.getByLabel("Issuer").selectOption({ label: `Trial Bank ${id}` });
  await editor.getByLabel("Card name").fill("Everyday");
  await editor.getByLabel("Network").selectOption("VISA");
  await editor.getByLabel("Official page").fill("https://trial-bank.example/everyday");
  await editor.getByRole("dialog").getByRole("button", { name: "Add card" }).click();
  await editor.getByRole("button", { name: "New version" }).click();
  await editor.getByLabel("Why is this needed?").selectOption("INITIAL");
  await editor.getByLabel("What changes?").fill("First terms");
  await editor.getByRole("button", { name: "Create draft" }).click();
  await expect(editor.getByText("Add at least one earning rule")).toBeVisible();
  const versionUrl = editor.url();

  await editor.goto(sourceUrl);
  await editor
    .getByRole("listitem")
    .filter({ hasText: "2% cashback" })
    .getByRole("button", { name: "Check and add" })
    .click();
  await editor
    .getByLabel("Draft", { exact: true })
    .selectOption({ label: `Trial Bank ${id} Everyday, version 1` });
  await expectAccessible(editor);
  await editor.getByRole("button", { name: "Add to draft" }).click();
  await expect(editor.getByText("Accepted")).toBeVisible();

  await editor.goto(versionUrl);
  await editor.getByRole("button", { name: "Add fee" }).click();
  await editor.getByLabel("Key", { exact: true }).fill("annual_fee");
  await editor.getByLabel("Amount").fill("300");
  await editor.getByRole("button", { name: "Cite a new quote" }).click();
  await editor.getByLabel("Document").selectOption({ label: `Trial terms ${id}` });
  await editor.getByLabel("Exact quote").fill("Annual fee of ₹300 plus GST.");
  await editor.getByRole("button", { name: "Save quote" }).click();
  await expect(editor.getByText("Found in the document")).toBeVisible();
  await editor.getByRole("dialog").getByRole("button", { name: "Save", exact: true }).click();
  await expect(editor.getByText("annual_fee")).toBeVisible();

  await editor.getByRole("button", { name: "Add test calculation" }).click();
  await editor.getByLabel("Key", { exact: true }).fill("simple");
  await editor.getByLabel("Description").fill("₹1,000 at 2%");
  await editor.getByLabel("Purchase ₹").fill("1000");
  await editor.getByLabel("Rupees you expect").fill("30");
  await editor.getByRole("dialog").getByRole("button", { name: "Save", exact: true }).click();
  await expect(
    editor.getByText("Expected 0 points and ₹30, but the rules give 0 points and ₹20"),
  ).toBeVisible();
  await editor
    .getByRole("listitem")
    .filter({ hasText: "simple" })
    .getByRole("button", { name: "Edit" })
    .click();
  await editor.getByLabel("Rupees you expect").fill("20");
  await editor.getByRole("dialog").getByRole("button", { name: "Save", exact: true }).click();
  await expect(editor.getByText("Fix these before submitting")).toBeHidden();
  await editor.getByRole("button", { name: "Submit for review" }).click();
  await expect(editor.getByText("Another reviewer has to approve")).toBeVisible();

  const reviewer = await adminPage(browser, "reviewer@example.com");
  await reviewer.getByRole("link", { name: "Review queue" }).click();
  await reviewer.getByRole("link", { name: `Trial Bank ${id} Everyday, version 1` }).click();
  await reviewer.getByRole("button", { name: "Approve" }).click();
  await reviewer.getByRole("button", { name: "Publish" }).click();
  await reviewer.getByLabel("First day these rules apply").fill("2026-01-01");
  await reviewer.getByRole("dialog").getByRole("button", { name: "Publish" }).click();
  await expect(reviewer.getByText("1 Jan 2026 onwards")).toBeVisible();
  await expectAccessible(reviewer);
  await reviewer.getByRole("link", { name: "Audit log" }).click();
  await expect(reviewer.getByText("The chain is intact")).toBeVisible();
  await expect(reviewer.getByRole("cell", { name: "rule version: publish" }).first()).toBeVisible();
  await expectAccessible(reviewer);
});

test("an offer needs a source and a second person, then it can be withdrawn", async ({ browser }) => {
  const id = Date.now().toString(36);
  const title = `₹70 off trial ${id}`;
  const editor = await adminPage(browser, "editor@example.com");
  await editor.getByRole("link", { name: "Offers" }).click();
  await editor.getByRole("button", { name: "Add offer" }).click();
  await editor.getByLabel("Title").fill(title);
  await editor.getByLabel("Shop (optional)").selectOption({ label: "CineBox (demo)" });
  await editor.getByLabel("Value", { exact: true }).fill("70");
  await editor.getByLabel("First day").fill("2026-12-01");
  await editor.getByLabel("Last day").fill("2027-12-31");
  await editor.getByRole("button", { name: "Add condition" }).click();
  await editor.getByLabel("Condition", { exact: true }).selectOption("NETWORK_IN");
  await editor.getByLabel("Networks", { exact: true }).fill("VISA");
  await expectAccessible(editor);
  await editor.getByRole("dialog").getByRole("button", { name: "Save", exact: true }).click();
  const row = (page: Page) => page.getByRole("listitem").filter({ hasText: title });
  await row(editor).getByRole("button", { name: "Submit for review" }).click();
  await expect(row(editor).getByRole("alert")).toBeVisible();

  await row(editor).getByRole("button", { name: "Edit" }).click();
  await editor.getByRole("button", { name: "Cite a new quote" }).click();
  await editor.getByLabel("Document").selectOption({ label: "Bank offers at demo shops" });
  await editor.getByLabel("Exact quote").fill("10% instant discount up to ₹750 with Visa credit cards");
  await editor.getByRole("button", { name: "Save quote" }).click();
  await expect(editor.getByText("Found in the document")).toBeVisible();
  await editor.getByRole("dialog").getByRole("button", { name: "Save", exact: true }).click();
  await row(editor).getByRole("button", { name: "Submit for review" }).click();
  await expect(row(editor).getByText("Another reviewer has to publish")).toBeVisible();

  const reviewer = await adminPage(browser, "reviewer@example.com");
  await reviewer.getByRole("link", { name: "Review queue" }).click();
  await reviewer.getByRole("link", { name: "Open offers" }).click();
  await row(reviewer).getByRole("button", { name: "Publish offer" }).click();
  await expect(row(reviewer).getByText("Published")).toBeVisible();
  await expectAccessible(reviewer);
  await row(reviewer).getByRole("button", { name: "Withdraw" }).click();
  await reviewer.getByLabel("Why?").fill("Trial finished");
  await reviewer.getByRole("button", { name: "Withdraw offer" }).click();
  await expect(row(reviewer).getByText("Withdrawn")).toBeVisible();
});

test("a customer session does not open the admin area", async ({ page }) => {
  await signIn(page);
  await page.goto("/admin");
  await expect(page).toHaveURL(/\/admin\/login/);
  await expectAccessible(page);
  await expectFits(page);
});
