import { test as setup, expect } from "@playwright/test";
import path from "node:path";

const AUTH_DIR = path.join(__dirname, ".auth");

const ROLES = [
  { name: "free", email: "qa-user@aetharis.test", password: "QaTest2026!" },
  { name: "premium", email: "qa-premium@aetharis.test", password: "QaTest2026!" },
  { name: "admin", email: "qa-admin@aetharis.test", password: "QaTest2026!" },
] as const;

for (const role of ROLES) {
  setup(`authenticate as ${role.name}`, async ({ page }) => {
    await page.goto("/login");

    await page.getByLabel(/email/i).fill(role.email);
    await page.getByLabel(/password/i).fill(role.password);
    await page.getByRole("button", { name: /sign in|log in|submit/i }).click();

    // Wait for redirect to homepage after successful login
    await expect(page).toHaveURL("/", { timeout: 10_000 });

    await page.context().storageState({
      path: path.join(AUTH_DIR, `${role.name}.json`),
    });
  });
}
