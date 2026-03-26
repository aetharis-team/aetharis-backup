import type { TLESatellite } from "../types-tle";

export type SortField = "name" | "norad_id" | "epoch" | "inclination" | "period" | "eccentricity";
export type SortDir = "asc" | "desc";

export function getOmm(sat: TLESatellite, key: string): unknown {
  return (sat.omm as unknown as Record<string, unknown>)[key];
}

export function formatEpoch(sat: TLESatellite): string {
  const epoch = sat.epoch;
  if (!epoch) return "-";
  const d = new Date(epoch);
  return isNaN(d.getTime()) ? "-" : d.toLocaleDateString();
}

export function getNumericField(sat: TLESatellite, ommKey: string): number | null {
  const v = getOmm(sat, ommKey);
  return typeof v === "number" ? v : null;
}

export function meanMotionToPeriod(meanMotion: number | null): number | null {
  if (meanMotion === null || meanMotion <= 0) return null;
  return 1440 / meanMotion;
}

export function sortValue(sat: TLESatellite, field: SortField): string | number {
  switch (field) {
    case "name":
      return sat.name ?? "";
    case "norad_id":
      return sat.norad_id ?? 0;
    case "epoch":
      return sat.epoch ?? "";
    case "inclination":
      return getNumericField(sat, "INCLINATION") ?? 0;
    case "period":
      return meanMotionToPeriod(getNumericField(sat, "MEAN_MOTION")) ?? 0;
    case "eccentricity":
      return getNumericField(sat, "ECCENTRICITY") ?? 0;
  }
}
