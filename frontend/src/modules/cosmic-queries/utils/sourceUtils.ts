import type { AnomalyResponse } from "@/api/types";
import type { AladinSourceData, SourceAnomalyInfo, AnomalySeverity } from "../types";

/** Column names used across astronomical catalogs to identify individual sources. */
export const SOURCE_ID_KEYS = ["source_id", "SOURCE_ID", "DESIGNATION", "designation"];

/**
 * Extract the source identifier from a catalog row by trying known column names.
 * Returns null if none of the known keys are present.
 */
export function findSourceId(row: Record<string, unknown>): string | null {
  for (const key of SOURCE_ID_KEYS) {
    if (row[key] != null) return String(row[key]);
  }
  return null;
}

export const RA_KEYS = ["ra", "RA", "_RAJ2000", "ra_ep2000", "RAJ2000"];
export const DEC_KEYS = ["dec", "Dec", "DEC", "_DEJ2000", "dec_ep2000", "DEJ2000"];

export function findField(row: Record<string, unknown>, keys: string[]): number | null {
  for (const key of keys) {
    const val = row[key];
    if (val != null && typeof val === "number") return val;
    if (val != null && typeof val === "string") {
      const parsed = parseFloat(val);
      if (!isNaN(parsed)) return parsed;
    }
  }
  return null;
}

export function mapToAladinSources(data: Record<string, unknown>[]): AladinSourceData[] {
  const result: AladinSourceData[] = [];
  for (const row of data) {
    const ra = findField(row, RA_KEYS);
    const dec = findField(row, DEC_KEYS);
    const sourceId = findSourceId(row);
    if (ra != null && dec != null && sourceId) {
      result.push({ source_id: sourceId, ra, dec, ...row });
    }
  }
  return result;
}

export function buildAnomalyMap(anomalyResult: AnomalyResponse | null): Map<string, SourceAnomalyInfo> | null {
  if (!anomalyResult?.source_anomalies) return null;
  const map = new Map<string, SourceAnomalyInfo>();
  const sourceAnomalies = anomalyResult.source_anomalies as Record<
    string,
    { score?: number; severity?: string; anomaly_count?: number }
  >;
  for (const [sourceId, info] of Object.entries(sourceAnomalies)) {
    map.set(sourceId, {
      score: info.score ?? 0,
      severity: (info.severity as AnomalySeverity) ?? "low",
      anomaly_count: info.anomaly_count ?? 0,
    });
  }
  return map;
}
