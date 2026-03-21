import { test as base } from "@playwright/test";
import fs from "fs";
import path from "path";

export type AuthRole = "free" | "premium" | "admin";

const AUTH_DIR = path.join(__dirname, ".auth");

/**
 * Custom test fixture that intercepts /auth/refresh to return the cached
 * access token from the setup project. This prevents JTI rotation from
 * invalidating the shared storageState cookie across parallel test contexts.
 */
export const test = base.extend<{ role: AuthRole }>({
  role: ["free", { option: true }],

  page: async ({ page, role }, use) => {
    const tokenPath = path.join(AUTH_DIR, `${role}-token.txt`);
    const accessToken = fs.readFileSync(tokenPath, "utf8").trim();

    await page.route("**/api/v1/auth/refresh", (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ access_token: accessToken }),
      }),
    );

    await use(page);
  },
});

export { expect } from "@playwright/test";
