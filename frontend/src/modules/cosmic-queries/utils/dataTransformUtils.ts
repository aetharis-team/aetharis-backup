// Data transformation utilities extracted from cosmic-queries components

import type { AnomalyResponse } from "@/api/types";
import type { HRDataPoint } from "../types";
import { computeAbsoluteMag } from "./astronomyUtils";
import { SOURCE_ID_KEYS } from "./sourceUtils";

export interface BinData {
  x0: number;
  x1: number;
  countAll: number;
  countSelected: number;
}

export function getNumericColumns(data: Record<string, unknown>[]): string[] {
  if (data.length === 0) return [];
  const first = data[0];
  if (!first) return [];
  return Object.keys(first).filter((key) => {
    if (SOURCE_ID_KEYS.includes(key)) return false;
    const val = first[key];
    return typeof val === "number" && isFinite(val);
  });
}

export function computeBins(values: number[], selectedValues: number[], nBins: number): BinData[] {
  if (values.length === 0) return [];
  const min = Math.min(...values);
  const max = Math.max(...values);
  if (min === max) return [{ x0: min - 0.5, x1: max + 0.5, countAll: values.length, countSelected: selectedValues.length }];

  const binWidth = (max - min) / nBins;
  const bins: BinData[] = [];
  for (let i = 0; i < nBins; i++) {
    bins.push({ x0: min + i * binWidth, x1: min + (i + 1) * binWidth, countAll: 0, countSelected: 0 });
  }

  for (const v of values) {
    const idx = Math.min(Math.floor((v - min) / binWidth), nBins - 1);
    bins[idx]!.countAll++;
  }
  for (const v of selectedValues) {
    const idx = Math.min(Math.floor((v - min) / binWidth), nBins - 1);
    bins[idx]!.countSelected++;
  }

  return bins;
}

export function computeStats(values: number[]): { median: number; std: number; min: number; max: number } {
  const sorted = [...values].sort((a, b) => a - b);
  const n = sorted.length;
  const median = n % 2 === 0 ? ((sorted[n / 2 - 1]! + sorted[n / 2]!) / 2) : sorted[Math.floor(n / 2)]!;
  const mean = values.reduce((a, b) => a + b, 0) / n;
  const variance = values.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1);
  return { median, std: Math.sqrt(variance), min: sorted[0]!, max: sorted[n - 1]! };
}

export function exportCSV(data: Record<string, unknown>[]): void {
  if (data.length === 0) return;
  const first = data[0];
  if (!first) return;
  const headers = Object.keys(first);
  const rows = data.map((row) =>
    headers.map((h) => {
      const val = row[h];
      const str = val != null ? String(val) : "";
      if (str.includes(",") || str.includes('"') || str.includes("\n")) {
        return `"${str.replace(/"/g, '""')}"`;
      }
      return str;
    }).join(","),
  );
  const csv = [headers.join(","), ...rows].join("\n");
  const blob = new Blob([csv], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "cosmic-queries-results.csv";
  a.click();
  URL.revokeObjectURL(url);
}

export function extractHRPoints(
  data: Record<string, unknown>[],
  anomalyResult: AnomalyResponse | null,
): { points: HRDataPoint[]; totalSources: number; plottedCount: number } {
  if (!data.length) {
    return { points: [] as HRDataPoint[], totalSources: 0, plottedCount: 0 };
  }

  const total = data.length;
  const anomalyMap = new Map<string, string>();
  if (anomalyResult?.source_anomalies) {
    for (const [sourceId, info] of Object.entries(anomalyResult.source_anomalies)) {
      const severity = (info as Record<string, unknown>)?.severity;
      if (typeof severity === "string") {
        anomalyMap.set(sourceId, severity);
      }
    }
  }

  const hrPoints: HRDataPoint[] = [];
  for (const row of data) {
    const mag = row.phot_g_mean_mag as number | undefined;
    const parallax = row.parallax as number | undefined;
    if (mag == null || parallax == null || parallax <= 0) continue;

    let bpRp = row.bp_rp as number | undefined;
    if (bpRp == null) {
      const bpMag = row.phot_bp_mean_mag as number | undefined;
      const rpMag = row.phot_rp_mean_mag as number | undefined;
      if (bpMag != null && rpMag != null) {
        bpRp = bpMag - rpMag;
      }
    }
    if (bpRp == null) continue;

    const sourceId = String(row.source_id ?? "");
    hrPoints.push({
      bp_rp: bpRp,
      abs_mag: computeAbsoluteMag(mag, parallax),
      source_id: sourceId || undefined,
      anomaly_severity: anomalyMap.get(sourceId) as HRDataPoint["anomaly_severity"],
    });
  }

  return { points: hrPoints, totalSources: total, plottedCount: hrPoints.length };
}

export function extractSourceMagnitudes(
  row: Record<string, unknown>,
  pattern: RegExp,
): { band: string; value: number; error: number | undefined }[] {
  const mags: { band: string; value: number; error: number | undefined }[] = [];
  for (const [key, val] of Object.entries(row)) {
    if (!pattern.test(key)) continue;
    if (typeof val !== "number" || !isFinite(val)) continue;
    const errKey = key.replace(/_mag$/, "_mag_err").replace(/^phot_/, "phot_").replace(/_mean_mag/, "_mean_mag");
    // Try common error key patterns
    const errVal = row[`${key}_err`] ?? row[`e_${key}`] ?? row[errKey];
    const errorNum = typeof errVal === "number" && isFinite(errVal) ? errVal : undefined;
    mags.push({ band: key, value: val, error: errorNum });
  }
  return mags;
}
