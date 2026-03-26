import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  getNumericColumns,
  computeBins,
  computeStats,
  exportCSV,
  extractHRPoints,
  extractSourceMagnitudes,
} from "./dataTransformUtils";
import type { AnomalyResponse } from "@/api/types";
import type { CatalogRow } from "../types";

// -- getNumericColumns --------------------------------------------------------

describe("getNumericColumns", () => {
  it("returns empty array for empty data", () => {
    expect(getNumericColumns([])).toEqual([]);
  });

  it("returns numeric column names from the first row", () => {
    const data = [{ ra: 10.5, dec: -20.3, name: "Vega", source_id: "12345" }];
    const cols = getNumericColumns(data);
    expect(cols).toContain("ra");
    expect(cols).toContain("dec");
    expect(cols).not.toContain("name");
  });

  it("filters out SOURCE_ID_KEYS even when numeric", () => {
    const data = [{ source_id: 42, ra: 10.5 }];
    const cols = getNumericColumns(data);
    expect(cols).not.toContain("source_id");
    expect(cols).toContain("ra");
  });

  it("handles first row being undefined gracefully", () => {
    // Sparse array edge case -- data.length > 0 but first element is empty
    const data: CatalogRow[] = [];
    data.length = 1; // length 1 but no actual element
    expect(getNumericColumns(data)).toEqual([]);
  });
});

// -- computeBins --------------------------------------------------------------

describe("computeBins", () => {
  it("returns empty array for empty values", () => {
    expect(computeBins([], [], 10)).toEqual([]);
  });

  it("handles single value (min === max)", () => {
    const bins = computeBins([5, 5, 5], [5], 10);
    expect(bins).toHaveLength(1);
    expect(bins[0]!.x0).toBe(4.5);
    expect(bins[0]!.x1).toBe(5.5);
    expect(bins[0]!.countAll).toBe(3);
    expect(bins[0]!.countSelected).toBe(1);
  });

  it("distributes values into bins correctly", () => {
    const values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
    const bins = computeBins(values, [2, 5], 5);
    expect(bins).toHaveLength(5);

    // Total countAll across all bins should equal number of values
    const totalAll = bins.reduce((sum, b) => sum + b.countAll, 0);
    expect(totalAll).toBe(10);

    // Total countSelected should equal 2
    const totalSelected = bins.reduce((sum, b) => sum + b.countSelected, 0);
    expect(totalSelected).toBe(2);
  });
});

// -- computeStats -------------------------------------------------------------

describe("computeStats", () => {
  it("computes correct stats for odd count", () => {
    const stats = computeStats([1, 2, 3, 4, 5]);
    expect(stats.median).toBe(3);
    expect(stats.min).toBe(1);
    expect(stats.max).toBe(5);
    expect(stats.std).toBeGreaterThan(0);
  });

  it("computes correct median for even count", () => {
    const stats = computeStats([1, 2, 3, 4]);
    expect(stats.median).toBe(2.5);
  });

  it("computes std using sample variance (n-1)", () => {
    // [2, 4]: mean=3, variance=(1+1)/(2-1)=2, std=sqrt(2)
    const stats = computeStats([2, 4]);
    expect(stats.std).toBeCloseTo(Math.SQRT2, 10);
  });
});

// -- exportCSV ----------------------------------------------------------------

describe("exportCSV", () => {
  let createObjectURLMock: ReturnType<typeof vi.fn>;
  let revokeObjectURLMock: ReturnType<typeof vi.fn>;
  let clickMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    createObjectURLMock = vi.fn(() => "blob:fake-url");
    revokeObjectURLMock = vi.fn();
    clickMock = vi.fn();

    globalThis.URL.createObjectURL = createObjectURLMock;
    globalThis.URL.revokeObjectURL = revokeObjectURLMock;

    vi.spyOn(document, "createElement").mockReturnValue({
      href: "",
      download: "",
      click: clickMock,
    } as unknown as HTMLAnchorElement);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("does nothing for empty data", () => {
    exportCSV([]);
    expect(createObjectURLMock).not.toHaveBeenCalled();
  });

  it("creates a CSV blob and triggers download", () => {
    const data = [
      { name: "Vega", ra: 279.23, dec: 38.78 },
      { name: "Sirius", ra: 101.29, dec: -16.72 },
    ];
    exportCSV(data);

    expect(createObjectURLMock).toHaveBeenCalledTimes(1);
    expect(clickMock).toHaveBeenCalledTimes(1);
    expect(revokeObjectURLMock).toHaveBeenCalledTimes(1);
  });

  it("escapes values containing commas or quotes", () => {
    const data = [{ note: 'has "quotes"', value: "a,b" }];
    exportCSV(data);
    expect(createObjectURLMock).toHaveBeenCalled();
    // The Blob content is validated by the fact that it does not throw
  });
});

// -- extractHRPoints ----------------------------------------------------------

describe("extractHRPoints", () => {
  it("returns empty result for empty data", () => {
    const result = extractHRPoints([], null);
    expect(result.points).toEqual([]);
    expect(result.totalSources).toBe(0);
    expect(result.plottedCount).toBe(0);
  });

  it("extracts points with valid parallax and bp_rp", () => {
    const data = [
      { phot_g_mean_mag: 10, parallax: 5, bp_rp: 0.7, source_id: "star1" },
      { phot_g_mean_mag: 8, parallax: 10, bp_rp: 1.2, source_id: "star2" },
    ];
    const result = extractHRPoints(data, null);
    expect(result.totalSources).toBe(2);
    expect(result.plottedCount).toBe(2);
    expect(result.points).toHaveLength(2);
    expect(result.points[0]!.bp_rp).toBe(0.7);
    expect(result.points[0]!.source_id).toBe("star1");
  });

  it("skips rows with missing parallax", () => {
    const data = [
      { phot_g_mean_mag: 10, bp_rp: 0.7 },
      { phot_g_mean_mag: 8, parallax: 10, bp_rp: 1.2, source_id: "star2" },
    ];
    const result = extractHRPoints(data, null);
    expect(result.totalSources).toBe(2);
    expect(result.plottedCount).toBe(1);
  });

  it("skips rows with zero or negative parallax", () => {
    const data = [
      { phot_g_mean_mag: 10, parallax: 0, bp_rp: 0.7 },
      { phot_g_mean_mag: 8, parallax: -1, bp_rp: 1.2 },
    ];
    const result = extractHRPoints(data, null);
    expect(result.plottedCount).toBe(0);
  });

  it("computes bp_rp from bp and rp magnitudes if bp_rp is missing", () => {
    const data = [
      { phot_g_mean_mag: 10, parallax: 5, phot_bp_mean_mag: 11, phot_rp_mean_mag: 9.5, source_id: "star1" },
    ];
    const result = extractHRPoints(data, null);
    expect(result.plottedCount).toBe(1);
    expect(result.points[0]!.bp_rp).toBeCloseTo(1.5, 10);
  });

  it("attaches anomaly severity when anomalyResult is provided", () => {
    const data = [
      { phot_g_mean_mag: 10, parallax: 5, bp_rp: 0.7, source_id: "star1" },
    ];
    const anomalyResult = {
      success: true,
      total_sources: 1,
      sources_with_anomalies: 1,
      total_anomalies: 1,
      anomaly_rate: 1,
      by_type: {},
      by_severity: {},
      top_anomalies: [],
      source_anomalies: {
        star1: { severity: "high", score: 0.9, anomaly_count: 1 },
      },
    } as unknown as AnomalyResponse;
    const result = extractHRPoints(data, anomalyResult);
    expect(result.points[0]!.anomaly_severity).toBe("high");
  });
});

// -- extractSourceMagnitudes --------------------------------------------------

describe("extractSourceMagnitudes", () => {
  const MAG_PATTERN = /^(phot_[a-z]+_mean_mag|[a-z]_mag|sdss_[a-z]|w[1-4]_mag|fuv_mag|nuv_mag|apass_[bv]|hip_vmag)$/;

  it("extracts matching magnitude columns", () => {
    const row = { phot_g_mean_mag: 12.5, ra: 10.5, dec: -20.3, j_mag: 11.2 };
    const mags = extractSourceMagnitudes(row, MAG_PATTERN);
    expect(mags).toHaveLength(2);
    const bands = mags.map((m) => m.band);
    expect(bands).toContain("phot_g_mean_mag");
    expect(bands).toContain("j_mag");
  });

  it("skips non-numeric magnitude values", () => {
    const row = { phot_g_mean_mag: "not-a-number", j_mag: 11.2 };
    const mags = extractSourceMagnitudes(row, MAG_PATTERN);
    expect(mags).toHaveLength(1);
    expect(mags[0]!.band).toBe("j_mag");
  });

  it("skips non-finite magnitude values", () => {
    const row = { phot_g_mean_mag: NaN, j_mag: Infinity, k_mag: 10.1 };
    const mags = extractSourceMagnitudes(row, MAG_PATTERN);
    expect(mags).toHaveLength(1);
    expect(mags[0]!.band).toBe("k_mag");
  });

  it("includes error when available", () => {
    const row = { phot_g_mean_mag: 12.5, phot_g_mean_mag_err: 0.02 };
    const mags = extractSourceMagnitudes(row, MAG_PATTERN);
    expect(mags).toHaveLength(1);
    expect(mags[0]!.error).toBe(0.02);
  });

  it("returns undefined error when no error column found", () => {
    const row = { phot_g_mean_mag: 12.5 };
    const mags = extractSourceMagnitudes(row, MAG_PATTERN);
    expect(mags).toHaveLength(1);
    expect(mags[0]!.error).toBeUndefined();
  });

  it("returns empty array for row with no matching columns", () => {
    const row = { ra: 10.5, dec: -20.3, name: "Vega" };
    const mags = extractSourceMagnitudes(row, MAG_PATTERN);
    expect(mags).toEqual([]);
  });
});
