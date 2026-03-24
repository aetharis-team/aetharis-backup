import { describe, expect, it } from "vitest";
import {
  SOURCE_ID_KEYS,
  findSourceId,
  findField,
  RA_KEYS,
  DEC_KEYS,
  mapToAladinSources,
  buildAnomalyMap,
} from "./sourceUtils";
import type { AnomalyResponse } from "@/api/types";

describe("SOURCE_ID_KEYS", () => {
  it("contains the expected column names", () => {
    expect(SOURCE_ID_KEYS).toEqual(["source_id", "SOURCE_ID", "DESIGNATION", "designation"]);
  });
});

describe("findSourceId", () => {
  it("returns source_id when present", () => {
    expect(findSourceId({ source_id: "HD 1234", ra: 10.5 })).toBe("HD 1234");
  });

  it("returns SOURCE_ID when present", () => {
    expect(findSourceId({ SOURCE_ID: "TYC 6789" })).toBe("TYC 6789");
  });

  it("returns DESIGNATION when present", () => {
    expect(findSourceId({ DESIGNATION: "Vega" })).toBe("Vega");
  });

  it("returns designation (lowercase) when present", () => {
    expect(findSourceId({ designation: "Sirius" })).toBe("Sirius");
  });

  it("prefers source_id over other keys", () => {
    expect(findSourceId({ source_id: "A", DESIGNATION: "B" })).toBe("A");
  });

  it("returns null when no known key is present", () => {
    expect(findSourceId({ ra: 10.5, dec: -20.3 })).toBeNull();
  });

  it("returns null for an empty row", () => {
    expect(findSourceId({})).toBeNull();
  });

  it("converts numeric values to strings", () => {
    expect(findSourceId({ source_id: 42 })).toBe("42");
  });

  it("skips null values and tries next key", () => {
    expect(findSourceId({ source_id: null, DESIGNATION: "Betelgeuse" })).toBe("Betelgeuse");
  });
});

// -- findField ----------------------------------------------------------------

describe("findField", () => {
  it("returns numeric value when key is found", () => {
    expect(findField({ ra: 10.5, dec: -20.3 }, RA_KEYS)).toBe(10.5);
  });

  it("parses string values to numbers", () => {
    expect(findField({ ra: "10.5" }, RA_KEYS)).toBe(10.5);
  });

  it("returns null when no matching key exists", () => {
    expect(findField({ x: 10.5 }, RA_KEYS)).toBeNull();
  });

  it("returns null for unparseable string values", () => {
    expect(findField({ ra: "not-a-number" }, ["ra"])).toBeNull();
  });

  it("tries keys in order and returns first match", () => {
    expect(findField({ RA: 5.0, ra: 10.5 }, RA_KEYS)).toBe(10.5); // "ra" comes before "RA" in RA_KEYS
  });
});

// -- RA_KEYS / DEC_KEYS ------------------------------------------------------

describe("RA_KEYS", () => {
  it("contains expected coordinate column names", () => {
    expect(RA_KEYS).toContain("ra");
    expect(RA_KEYS).toContain("RA");
    expect(RA_KEYS).toContain("_RAJ2000");
  });
});

describe("DEC_KEYS", () => {
  it("contains expected coordinate column names", () => {
    expect(DEC_KEYS).toContain("dec");
    expect(DEC_KEYS).toContain("DEC");
    expect(DEC_KEYS).toContain("_DEJ2000");
  });
});

// -- mapToAladinSources -------------------------------------------------------

describe("mapToAladinSources", () => {
  it("converts valid rows with ra, dec, and source_id", () => {
    const data = [
      { ra: 10.5, dec: -20.3, source_id: "star1", phot_g_mean_mag: 12.0 },
      { ra: 15.0, dec: 30.0, source_id: "star2" },
    ];
    const result = mapToAladinSources(data);
    expect(result).toHaveLength(2);
    expect(result[0]!.source_id).toBe("star1");
    expect(result[0]!.ra).toBe(10.5);
    expect(result[0]!.dec).toBe(-20.3);
  });

  it("skips rows missing coordinates", () => {
    const data = [
      { source_id: "star1" }, // no ra/dec
      { ra: 15.0, dec: 30.0, source_id: "star2" },
    ];
    const result = mapToAladinSources(data);
    expect(result).toHaveLength(1);
    expect(result[0]!.source_id).toBe("star2");
  });

  it("skips rows missing source_id", () => {
    const data = [
      { ra: 10.5, dec: -20.3 }, // no source_id
    ];
    const result = mapToAladinSources(data);
    expect(result).toHaveLength(0);
  });

  it("returns empty array for empty input", () => {
    expect(mapToAladinSources([])).toEqual([]);
  });
});

// -- buildAnomalyMap ----------------------------------------------------------

describe("buildAnomalyMap", () => {
  it("returns null when input is null", () => {
    expect(buildAnomalyMap(null)).toBeNull();
  });

  it("returns null when source_anomalies is missing", () => {
    const result = buildAnomalyMap({
      success: true,
      total_sources: 0,
      sources_with_anomalies: 0,
      total_anomalies: 0,
      anomaly_rate: 0,
      by_type: {},
      by_severity: {},
      top_anomalies: [],
      source_anomalies: undefined as unknown as Record<string, unknown>,
    } as unknown as AnomalyResponse);
    expect(result).toBeNull();
  });

  it("builds a map from valid anomaly result", () => {
    const anomalyResult = {
      success: true,
      total_sources: 2,
      sources_with_anomalies: 2,
      total_anomalies: 3,
      anomaly_rate: 1,
      by_type: {},
      by_severity: {},
      top_anomalies: [],
      source_anomalies: {
        star1: { score: 0.9, severity: "high", anomaly_count: 2 },
        star2: { score: 0.3, severity: "low", anomaly_count: 1 },
      },
    } as unknown as AnomalyResponse;

    const map = buildAnomalyMap(anomalyResult);
    expect(map).not.toBeNull();
    expect(map!.size).toBe(2);
    expect(map!.get("star1")).toEqual({ score: 0.9, severity: "high", anomaly_count: 2 });
    expect(map!.get("star2")).toEqual({ score: 0.3, severity: "low", anomaly_count: 1 });
  });

  it("defaults to score=0, severity=low, anomaly_count=0 when fields are missing", () => {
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
        star1: {},
      },
    } as unknown as AnomalyResponse;

    const map = buildAnomalyMap(anomalyResult);
    expect(map!.get("star1")).toEqual({ score: 0, severity: "low", anomaly_count: 0 });
  });
});
