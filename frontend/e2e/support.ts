import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type APIRequestContext, type Page } from "@playwright/test";

export const PASSWORD = "correct-horse-42";
export const DEMO_PASSWORD = "cardmetric-demo";
export const HEADERS = { "X-CardMetric-Request": "1" };

let counter = 0;
export const newEmail = () => `e2e-${Date.now().toString(36)}-${process.pid}-${counter++}@example.com`;

async function post(request: APIRequestContext, path: string, data: unknown) {
  const response = await request.post(`/api/v1${path}`, { data, headers: HEADERS });
  expect(response.ok(), `${path}: ${await response.text()}`).toBe(true);
  return response.json();
}

export const CARDS = {
  aurora: "aurora-voyager-gold-visa",
  boreal: "boreal-clickmax-visa",
  cobalt: "cobalt-shopback-mastercard",
  dune: "dune-dineout-rupay",
  everglade: "everglade-skyline-mastercard",
};

/** Creates a verified, logged-in user through the API. The browser context shares the session cookie. */
export async function signIn(page: Page, cards: string[] = []) {
  const email = newEmail();
  const { local_link: link } = await post(page.request, "/auth/register", {
    display_name: "Riya",
    email,
    password: PASSWORD,
    age_confirmed: true,
    privacy_accepted: true,
  });
  await post(page.request, "/auth/verify-email", { token: link.split("token=")[1] });
  await post(page.request, "/auth/login", { email, password: PASSWORD });
  for (const card_slug of cards) await post(page.request, "/cards", { card_slug });
  return { email, post: (path: string, data: unknown) => post(page.request, path, data) };
}

export async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" | ")}`)).toEqual([]);
}

/** No page may scroll sideways. */
export async function expectFits(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
}

/** Fails the test on any script error or unexpected console error. */
export const test = base.extend<{ cleanConsole: void }>({
  cleanConsole: [
    async ({ page }, use) => {
      const problems: string[] = [];
      page.on("pageerror", (error) => problems.push(error.message));
      page.on("console", (message) => {
        // The browser logs every 4xx response; those are asserted on screen instead.
        if (message.type() === "error" && !message.text().startsWith("Failed to load resource")) {
          problems.push(message.text());
        }
      });
      await use();
      expect(problems).toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };
