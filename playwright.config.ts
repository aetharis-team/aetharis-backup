import { defineConfig, devices } from "@playwright/test";
import type { AuthRole } from "./e2e/fixtures";

const AUTH_DIR = "./e2e/.auth";

export default defineConfig<{ role: AuthRole }>({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: "html",
  use: {
    baseURL: "http://cosmic:5173",
    trace: "on-first-retry",
    ...devices["Desktop Chrome"],
  },
  projects: [
    // --- Browser auth setup (generates .auth/ tokens) ---
    {
      name: "setup",
      testMatch: "auth.setup.ts",
    },

    // --- Browser tests (depend on setup) ---
    {
      name: "free",
      dependencies: ["setup"],
      testIgnore: /api\//,
      use: {
        role: "free",
        storageState: `${AUTH_DIR}/free.json`,
      },
    },
    {
      name: "premium",
      dependencies: ["setup"],
      testIgnore: /api\//,
      use: {
        role: "premium",
        storageState: `${AUTH_DIR}/premium.json`,
      },
    },
    {
      name: "admin",
      dependencies: ["setup"],
      testIgnore: /api\//,
      use: {
        role: "admin",
        storageState: `${AUTH_DIR}/admin.json`,
      },
    },

    // --- API tests (no browser, use JWT directly) ---
    {
      name: "api-free",
      testMatch: /api\/.*\.spec\.ts/,
      use: { role: "free" },
    },
    {
      name: "api-premium",
      testMatch: /api\/.*\.spec\.ts/,
      use: { role: "premium" },
    },
    {
      name: "api-admin",
      testMatch: /api\/.*\.spec\.ts/,
      use: { role: "admin" },
    },
  ],
});
