import { test, expect } from "../api-fixtures";

const BASE = "/api/v1/modules/launch-risk";

test.describe("LR-DATA-01: Sites and orbits @smoke", () => {
  test("GET /sites returns >= 3 sites", async ({ api }) => {
    const res = await api.get(`${BASE}/sites`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.sites.length).toBeGreaterThanOrEqual(3);
  });

  test("GET /orbits returns >= 3 orbits", async ({ api }) => {
    const res = await api.get(`${BASE}/orbits`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.orbits.length).toBeGreaterThanOrEqual(3);
  });
});

test.describe("LR-DATA-02: Assess risk @smoke", () => {
  test("POST /assess returns overall_score and risk_factors", async ({
    api,
  }) => {
    const res = await api.post(`${BASE}/assess`, {
      data: {
        launch_site: "Cape Canaveral",
        target_orbit: "LEO (400km)",
        launch_datetime: new Date().toISOString(),
      },
    });
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body).toHaveProperty("overall_score");
    expect(body).toHaveProperty("risk_factors");
  });
});

test.describe("LR-DATA-03: Data sources health @smoke", () => {
  test("GET /data-sources/status returns source statuses", async ({
    api,
  }) => {
    const res = await api.get(`${BASE}/data-sources/status`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body).toBeDefined();
  });
});

test.describe("LR: Assessments history", () => {
  test("GET /assessments returns list", async ({ api }) => {
    const res = await api.get(`${BASE}/assessments`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body).toHaveProperty("items");
    expect(body).toHaveProperty("total");
  });
});
