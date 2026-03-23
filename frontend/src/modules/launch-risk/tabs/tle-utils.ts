export type SortField = "name" | "norad_id" | "epoch" | "inclination" | "period" | "eccentricity";
export type SortDir = "asc" | "desc";

export function getOmm(sat: Record<string, unknown>, key: string): unknown {
  const omm = sat.omm as Record<string, unknown> | undefined;
  return omm?.[key];
}

export function formatEpoch(sat: Record<string, unknown>): string {
  const epoch = sat.epoch as string | null | undefined;
  if (!epoch) return "-";
  const d = new Date(epoch);
  return isNaN(d.getTime()) ? "-" : d.toLocaleDateString();
}

export function getNumericField(sat: Record<string, unknown>, ommKey: string): number | null {
  const v = getOmm(sat, ommKey);
  return typeof v === "number" ? v : null;
}

export function meanMotionToPeriod(meanMotion: number | null): number | null {
  if (meanMotion === null || meanMotion <= 0) return null;
  return 1440 / meanMotion;
}

export function sortValue(sat: Record<string, unknown>, field: SortField): string | number {
  switch (field) {
    case "name":
      return (sat.name as string) ?? "";
    case "norad_id":
      return (sat.norad_id as number) ?? 0;
    case "epoch":
      return (sat.epoch as string) ?? "";
    case "inclination":
      return getNumericField(sat, "INCLINATION") ?? 0;
    case "period":
      return meanMotionToPeriod(getNumericField(sat, "MEAN_MOTION")) ?? 0;
    case "eccentricity":
      return getNumericField(sat, "ECCENTRICITY") ?? 0;
  }
}
