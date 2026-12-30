import { defineConfig, devices } from "@playwright/test";

const webUrl = process.env.E2E_BASE_URL ?? "http://localhost:3100";

/**
 * Runs against real servers and a separate database. scripts/e2e.sh prepares the database and starts both.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 45_000,
  expect: { timeout: 10_000 },
  retries: 0,
  workers: process.env.CI ? 2 : 4,
  fullyParallel: true,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: webUrl, trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] }, testIgnore: "admin.spec.ts" },
    { name: "mobile", use: { ...devices["Pixel 7"] }, grep: /@mobile/ },
    // Publishing changes card rules for everybody, so these run when nobody else is calculating.
    {
      name: "admin",
      use: { ...devices["Desktop Chrome"] },
      testMatch: "admin.spec.ts",
      dependencies: ["desktop", "mobile"],
    },
  ],
});
