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
    {
      name: "setup",
      testMatch: "auth.setup.ts",
    },
    {
      name: "free",
      dependencies: ["setup"],
      use: {
        role: "free",
        storageState: `${AUTH_DIR}/free.json`,
      },
    },
    {
      name: "premium",
      dependencies: ["setup"],
      use: {
        role: "premium",
        storageState: `${AUTH_DIR}/premium.json`,
      },
    },
    {
      name: "admin",
      dependencies: ["setup"],
      use: {
        role: "admin",
        storageState: `${AUTH_DIR}/admin.json`,
      },
    },
  ],
});
