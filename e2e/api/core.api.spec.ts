import { test, expect } from "../api-fixtures";

test.describe("Health endpoints @smoke", () => {
  test("GET /health/live returns 200", async ({ api }) => {
    const res = await api.get("/health/live");
    expect(res.status()).toBe(200);
  });

  test("GET /health/ready returns 200", async ({ api }) => {
    const res = await api.get("/health/ready");
    expect(res.status()).toBe(200);
  });
});

test.describe("Auth / User endpoints @smoke", () => {
  test("GET /api/v1/auth/me returns current user", async ({ api }) => {
    const res = await api.get("/api/v1/auth/me");
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body).toHaveProperty("email");
    expect(body).toHaveProperty("role");
    expect(body).toHaveProperty("id");
  });
});

test.describe("Status endpoint", () => {
  test("GET /api/v1/status/summary returns module status", async ({
    api,
  }) => {
    const res = await api.get("/api/v1/status/summary");
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body).toBeDefined();
  });
});
