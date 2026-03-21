import { test as base, expect, APIRequestContext } from "@playwright/test";

export type AuthRole = "free" | "premium" | "admin";

const API_BASE = "http://cosmic:8000";

const CREDENTIALS: Record<AuthRole, { email: string; password: string }> = {
  free: { email: "qa-user@aetharis.test", password: "QaTest2026!" },
  premium: { email: "qa-premium@aetharis.test", password: "QaTest2026!" },
  admin: { email: "qa-admin@aetharis.test", password: "QaTest2026!" },
};

// Token cache: login once per role per worker process
const tokenCache: Partial<Record<AuthRole, string>> = {};

async function getToken(
  playwright: { request: { newContext: typeof base.request.newContext } },
  role: AuthRole,
): Promise<string> {
  if (tokenCache[role]) return tokenCache[role]!;

  const ctx = await playwright.request.newContext({ baseURL: API_BASE });
  const creds = CREDENTIALS[role];
  const res = await ctx.post("/api/v1/auth/login", {
    data: { email: creds.email, password: creds.password },
  });
  if (!res.ok()) {
    throw new Error(
      `Login failed for ${role}: ${res.status()} ${await res.text()}`,
    );
  }
  const { access_token } = await res.json();
  await ctx.dispose();

  tokenCache[role] = access_token;
  return access_token;
}

export const test = base.extend<{
  role: AuthRole;
  api: APIRequestContext;
}>({
  role: ["free", { option: true }],

  api: async ({ role, playwright }, use) => {
    const token = await getToken(playwright, role);

    const ctx = await playwright.request.newContext({
      baseURL: API_BASE,
      extraHTTPHeaders: {
        Authorization: `Bearer ${token}`,
      },
    });

    await use(ctx);
    await ctx.dispose();
  },
});

export { expect };
