import { test as setup, expect } from "@playwright/test";
import path from "path";
import fs from "fs";

const AUTH_DIR = path.join(__dirname, ".auth");

const ROLES = [
  { name: "free", email: "qa-user@aetharis.test", password: "QaTest2026!" },
  { name: "premium", email: "qa-premium@aetharis.test", password: "QaTest2026!" },
  { name: "admin", email: "qa-admin@aetharis.test", password: "QaTest2026!" },
] as const;

for (const role of ROLES) {
  setup(`authenticate as ${role.name}`, async ({ page }) => {
    // Capture the access token from any authenticated request's Authorization header
    let accessToken = "";
    page.on("request", (request) => {
      const auth = request.headers()["authorization"];
      if (auth?.startsWith("Bearer ")) {
        accessToken = auth.slice(7);
      }
    });

    // Dismiss cookie banner so it doesn't block interactions in tests
    await page.addInitScript(() => {
      localStorage.setItem("aetharis-cookie-consent", "true");
    });

    await page.goto("/login");

    await page.getByLabel("Email").fill(role.email);
    await page.getByLabel("Password", { exact: true }).fill(role.password);
    await page.getByRole("button", { name: "Sign in" }).click();

    // Wait for the app to be fully initialized (sidebar loaded).
    // This confirms: login succeeded, redirect to /, checkSession completed,
    // shell rendered, and at least one authenticated API request was made.
    await expect(page.getByRole("button", { name: /logout/i })).toBeVisible({
      timeout: 15_000,
    });

    fs.mkdirSync(AUTH_DIR, { recursive: true });

    // Save storageState (has the rotated refresh cookie)
    await page.context().storageState({
      path: path.join(AUTH_DIR, `${role.name}.json`),
    });

    // Save the access token for test fixtures (route interception)
    fs.writeFileSync(
      path.join(AUTH_DIR, `${role.name}-token.txt`),
      accessToken,
    );
  });
}
