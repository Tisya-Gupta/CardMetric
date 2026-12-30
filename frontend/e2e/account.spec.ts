import { CARDS, expect, expectAccessible, expectFits, newEmail, PASSWORD, signIn, test } from "./support";

test("a new user registers, confirms the email, logs in and chooses cards", async ({ page }) => {
  const email = newEmail();
  await page.goto("/");
  await expectAccessible(page);
  await page.getByRole("link", { name: "Create account" }).first().click();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Enter your name")).toBeVisible();
  await expect(page.getByText("You must be 18 or older")).toBeVisible();

  await page.getByLabel("Name").fill("Riya");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByLabel("I'm 18 or older").check();
  await page.getByLabel(/I accept the/).check();
  await expectAccessible(page);
  await page.getByRole("button", { name: "Create account" }).click();

  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();
  await page.locator('a[href*="/verify-email?token="]').click();
  await expect(page.getByRole("heading", { name: "Email confirmed" })).toBeVisible();
  await page.getByRole("link", { name: "Log in" }).last().click();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();

  await expect(page.getByRole("heading", { name: "Which cards do you hold?" })).toBeVisible();
  await page.getByLabel(/Voyager Gold/).check();
  await page.getByLabel(/ShopBack/).check();
  await expect(page.getByText("2 cards selected")).toBeVisible();
  await expectAccessible(page);
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
});

test("wrong passwords and private pages are refused", async ({ page }) => {
  await page.goto("/cards");
  await expect(page).toHaveURL(/\/login\?next=%2Fcards/);
  await page.getByLabel("Email", { exact: true }).fill("nobody@example.com");
  await page.getByLabel("Password", { exact: true }).fill("not-the-password");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByText("Email or password is incorrect")).toBeVisible();
});

test("a session that ends during use leads back to the login page", async ({ page }) => {
  await signIn(page, [CARDS.aurora]);
  await page.goto("/cards");
  await expect(page.getByRole("button", { name: /Remove.*Voyager Gold/ })).toBeVisible();
  await page.context().clearCookies();
  await page.getByRole("link", { name: "Purchases", exact: true }).first().click();
  await expect(page).toHaveURL(/\/login\?next=%2Fpurchases/);

  // Somebody else logs in on the same screen and sees nothing of the first person.
  const cookies = await page.context().cookies();
  const { email } = await signIn(page);
  await page.context().clearCookies();
  await page.context().addCookies(cookies);
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
  await page.getByRole("link", { name: "My Cards" }).first().click();
  await expect(page.getByText("You have not added any cards")).toBeVisible();
});

test("the password can be reset", async ({ page }) => {
  const { email } = await signIn(page);
  await page.context().clearCookies();
  await page.goto("/forgot-password");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByRole("button", { name: /link/i }).click();
  await page.locator('a[href*="/reset-password?token="]').click();
  await page
    .getByLabel(/password/i)
    .first()
    .fill("another-horse-43");
  await page
    .getByRole("button", { name: /password/i })
    .last()
    .click();
  await expect(page.getByText(/password (was |has been )?(changed|updated|reset)/i).first()).toBeVisible();
});

test("settings: rename, change consent, delete the account", async ({ page }) => {
  await signIn(page);
  await page.goto("/settings");
  await page.getByLabel("Name").fill("Riya S");
  await page.getByRole("button", { name: "Save name" }).click();
  await expect(page.getByRole("status").getByText("Saved")).toBeVisible();
  await page.getByLabel("Email me when rewards are due").check();
  await expect(page.getByLabel("Email me when rewards are due")).toBeChecked();
  await expectAccessible(page);
  await expectFits(page);

  await page
    .getByRole("button", { name: /delete/i })
    .first()
    .click();
  const dialog = page.getByRole("dialog");
  await dialog.locator("input").fill(PASSWORD);
  await dialog.getByRole("button", { name: /delete/i }).click();
  await expect(page).toHaveURL(/\/(login)?$/);
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login/);
});

test("public pages are accessible and fit a phone @mobile", async ({ page }) => {
  for (const path of [
    "/",
    "/how-it-works",
    "/privacy",
    "/terms",
    "/login",
    "/register",
    "/forgot-password",
  ]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expectAccessible(page);
    await expectFits(page);
    await page.setViewportSize({ width: 320, height: 640 });
    await expectFits(page);
    await page.setViewportSize({ width: 412, height: 839 });
  }
  await page.goto("/no-such-page");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});
