import { test, expect } from "../fixtures";
import { test as baseTest, expect as baseExpect } from "@playwright/test";

// --- Authenticated tests (use custom fixture with route interception) ---

test("authenticated user lands on homepage", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL("/");
  await expect(page.getByRole("button", { name: /logout/i })).toBeVisible({
    timeout: 10_000,
  });
});

test("logout clears session and redirects to /login", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: /logout/i })).toBeVisible({
    timeout: 10_000,
  });

  // Stop intercepting /auth/refresh BEFORE logout.
  // Otherwise the axios 401 interceptor re-authenticates via our mock.
  await page.unroute("**/api/v1/auth/refresh");

  await page.getByRole("button", { name: /logout/i }).click();

  await expect(page).toHaveURL(/\/login/, { timeout: 10_000 });

  // After logout, navigating to a protected route should redirect to /login
  await page.goto("/");
  await expect(page).toHaveURL(/\/login/, { timeout: 10_000 });
});

test("authenticated user visiting /login is redirected to /", async ({ page }) => {
  await page.goto("/login");
  await expect(page).toHaveURL("/", { timeout: 10_000 });
});

// --- Unauthenticated test (fresh context, no cookies) ---
// Only run once (not per role) since it doesn't depend on auth state.

baseTest("unauthenticated user is redirected to /login", async ({ browser }) => {
  const context = await browser.newContext({
    storageState: { cookies: [], origins: [] },
  });
  const page = await context.newPage();

  await page.goto("http://cosmic:5173/");
  await baseExpect(page).toHaveURL(/\/login/, { timeout: 15_000 });

  await context.close();
});
