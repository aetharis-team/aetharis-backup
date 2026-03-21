import { test, expect } from "../api-fixtures";

const BASE = "/api/v1/modules/globe-3d";

// Globe-3D: satellite data served from local PostgreSQL + Redis CZML cache

test.describe("G-DATA-01: CZML loads satellite data @smoke", () => {
  test("POST /czml with stations category returns CZML data", async ({
    api,
  }) => {
    const res = await api.post(`${BASE}/czml`, {
      data: { category: "stations" },
    });
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(Array.isArray(body.czml)).toBe(true);
    expect(body.czml.length).toBeGreaterThanOrEqual(1);
    expect(body).toHaveProperty("object_count");
  });
});

test.describe("G-DATA-02: Orbital info for ISS @smoke", () => {
  test("GET /orbital-info/25544 returns orbital elements", async ({
    api,
  }) => {
    const res = await api.get(`${BASE}/orbital-info/25544`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body).toHaveProperty("inclination_deg");
    expect(body).toHaveProperty("period_minutes");
    expect(body).toHaveProperty("eccentricity");
    expect(body.inclination_deg).toBeGreaterThan(0);
    expect(body.inclination_deg).toBeLessThan(180);
    expect(body.period_minutes).toBeGreaterThan(0);
    expect(body.eccentricity).toBeGreaterThanOrEqual(0);
    expect(body.eccentricity).toBeLessThan(1);
  });
});

test.describe("G-DATA-03: All 10 categories load @full", () => {
  const categories = [
    "stations",
    "active",
    "starlink",
    "oneweb",
    "visual",
    "weather",
    "noaa",
    "gps-ops",
    "galileo",
    "debris",
  ];

  for (const category of categories) {
    test(`POST /czml category=${category} returns 2xx`, async ({ api }) => {
      const res = await api.post(`${BASE}/czml`, {
        data: { category },
      });
      expect(res.status()).toBeGreaterThanOrEqual(200);
      expect(res.status()).toBeLessThan(300);
    });
  }
});

test.describe("Globe 3D: Views and tracked", () => {
  test("GET /views returns list", async ({ api }) => {
    const res = await api.get(`${BASE}/views`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(Array.isArray(body)).toBe(true);
  });

  test("GET /tracked returns list", async ({ api }) => {
    const res = await api.get(`${BASE}/tracked`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(Array.isArray(body)).toBe(true);
  });
});
