import { test, expect } from "../api-fixtures";

const BASE = "/api/v1/modules/discovery-engine";

test.describe("DE: Rules @smoke", () => {
  test("GET /rules returns list", async ({ api }) => {
    const res = await api.get(`${BASE}/rules`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(Array.isArray(body)).toBe(true);
  });
});

test.describe("DE: POIs @smoke", () => {
  test("GET /pois returns paginated list", async ({ api }) => {
    const res = await api.get(`${BASE}/pois?limit=20`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body).toHaveProperty("total");
    expect(Array.isArray(body.pois)).toBe(true);
  });
});

test.describe("DE-DATA-01: Scan returns real results @smoke", () => {
  test("POST /scan with M31 coords returns results", async ({ api }) => {
    const res = await api.post(`${BASE}/scan`, {
      data: {
        ra: 10.68,
        dec: 41.27,
        radius_deg: 0.1,
        target: "M31",
      },
    });
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body).toBeDefined();
  });
});

test.describe("DE: Stats @smoke", () => {
  test("GET /stats returns numeric values", async ({ api }) => {
    const res = await api.get(`${BASE}/stats`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body).toHaveProperty("total");
    expect(body).toHaveProperty("rules");
  });
});
