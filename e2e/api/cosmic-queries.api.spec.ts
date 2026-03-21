import { test, expect } from "../api-fixtures";

const BASE = "/api/v1/modules/cosmic-queries";

// -- Catalogs --

test.describe("CQ-CAT-01: Catalogs @smoke", () => {
  test("GET /catalogs returns all 9 catalogs", async ({ api }) => {
    const res = await api.get(`${BASE}/catalogs`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    const names = Object.keys(body.catalogs);
    for (const expected of [
      "gaia",
      "2mass",
      "sdss",
      "allwise",
      "panstarrs",
      "galex",
      "apass",
      "hipparcos",
      "rosat",
    ]) {
      expect(names).toContain(expected);
    }
  });
});

// -- Name Resolver --

test.describe("CQ-CAT-02: Name resolver @smoke", () => {
  test("resolve Sirius returns plausible coords", async ({ api }) => {
    const res = await api.get(`${BASE}/resolve/Sirius`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.ra).toBeCloseTo(101.29, 0);
    expect(body.dec).toBeCloseTo(-16.72, 0);
  });

  test("resolve M31 returns plausible coords", async ({ api }) => {
    const res = await api.get(`${BASE}/resolve/M31`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.ra).toBeCloseTo(10.68, 0);
    expect(body.dec).toBeCloseTo(41.27, 0);
  });
});

// -- Single-catalog queries --
// Response format: { success, count, data, message, catalog }

test.describe("CQ-CAT-03: Gaia query @smoke", () => {
  test("query/gaia on M31 returns results with expected fields", async ({
    api,
  }) => {
    const res = await api.get(
      `${BASE}/query/gaia?ra=10.68&dec=41.27&radius=0.1`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.data.length).toBeGreaterThanOrEqual(1);
    const first = body.data[0];
    expect(first).toHaveProperty("source_id");
    expect(first).toHaveProperty("ra");
    expect(first).toHaveProperty("dec");
  });
});

test.describe("CQ-CAT-05: Deep catalog searches @full", () => {
  test("CQ-CAT-05a: Gaia M45 >= 10 results", async ({ api }) => {
    const res = await api.get(
      `${BASE}/query/gaia?ra=56.75&dec=24.12&radius=0.1`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.data.length).toBeGreaterThanOrEqual(10);
  });

  test("CQ-CAT-05b: 2MASS M45 >= 5 results", async ({ api }) => {
    const res = await api.get(
      `${BASE}/query/2mass?ra=56.75&dec=24.12&radius=0.1`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.data.length).toBeGreaterThanOrEqual(5);
    const first = body.data[0];
    expect(first).toHaveProperty("ra");
    expect(first).toHaveProperty("dec");
  });

  test("CQ-CAT-05c: SDSS M31 returns 200 (sparse coverage)", async ({
    api,
  }) => {
    const res = await api.get(
      `${BASE}/query/sdss?ra=10.68&dec=41.27&radius=0.1`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    // SDSS has partial sky coverage -- 0 results is valid for M31 center
    expect(Array.isArray(body.data)).toBe(true);
  });

  test("CQ-CAT-05d: AllWISE M45 >= 5 results", async ({ api }) => {
    const res = await api.get(
      `${BASE}/query/allwise?ra=56.75&dec=24.12&radius=0.1`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.data.length).toBeGreaterThanOrEqual(5);
  });

  test("CQ-CAT-05e: Pan-STARRS M45 >= 5 results", async ({ api }) => {
    const res = await api.get(
      `${BASE}/query/panstarrs?ra=56.75&dec=24.12&radius=0.1`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.data.length).toBeGreaterThanOrEqual(5);
  });

  test("CQ-CAT-05f: GALEX M31 returns 200 (sparse coverage)", async ({
    api,
  }) => {
    const res = await api.get(
      `${BASE}/query/galex?ra=10.68&dec=41.27&radius=0.1`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    // GALEX AIS has gaps -- 0 results is valid for M31 center
    expect(Array.isArray(body.data)).toBe(true);
  });

  test("CQ-CAT-05g: APASS M45 >= 1 result", async ({ api }) => {
    const res = await api.get(
      `${BASE}/query/apass?ra=56.75&dec=24.12&radius=0.1`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.data.length).toBeGreaterThanOrEqual(1);
  });

  test("CQ-CAT-05h: Hipparcos M45 wider radius", async ({ api }) => {
    const res = await api.get(
      `${BASE}/query/hipparcos?ra=56.75&dec=24.12&radius=0.5`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(Array.isArray(body.data)).toBe(true);
  });
});

// -- Out-of-coverage --

test.describe("CQ-CAT-06: Coverage edge cases @full", () => {
  test("SDSS returns 0 results for southern object (NGC 104)", async ({
    api,
  }) => {
    const res = await api.get(
      `${BASE}/query/sdss?ra=6.02&dec=-72.08&radius=0.1`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.data.length).toBe(0);
  });

  test("all-sky catalogs return results for southern object", async ({
    api,
  }) => {
    for (const catalog of ["gaia", "2mass", "allwise"]) {
      const res = await api.get(
        `${BASE}/query/${catalog}?ra=6.02&dec=-72.08&radius=0.1`,
      );
      expect(res.status()).toBe(200);
      const body = await res.json();
      expect(body.data.length).toBeGreaterThanOrEqual(1);
    }
  });
});

// -- Crossmatch --
// Response format: { success, count, data, ... }

test.describe("CQ-XM: Crossmatch @smoke", () => {
  test("CQ-XM-01: Gaia x 2MASS crossmatch M45", async ({ api }) => {
    const res = await api.get(
      `${BASE}/crossmatch?ra=56.75&dec=24.12&radius=0.1&include_2mass=true`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.data.length).toBeGreaterThanOrEqual(1);
  });

  test("CQ-XM-08: multi-catalog crossmatch M45", async ({ api }) => {
    const res = await api.get(
      `${BASE}/crossmatch?ra=56.75&dec=24.12&radius=0.1&include_2mass=true&include_allwise=true&include_panstarrs=true`,
    );
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(body.data.length).toBeGreaterThanOrEqual(1);
  });
});

// -- History & Saved Queries --
// Both return plain arrays

test.describe("History and saved queries", () => {
  test("GET /history returns list", async ({ api }) => {
    const res = await api.get(`${BASE}/history`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(Array.isArray(body)).toBe(true);
  });

  test("GET /saved-queries returns list", async ({ api }) => {
    const res = await api.get(`${BASE}/saved-queries`);
    expect(res.status()).toBe(200);
    const body = await res.json();
    expect(Array.isArray(body)).toBe(true);
  });
});
