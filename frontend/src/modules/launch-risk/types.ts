// -- UI types (frontend-only) ------------------------------------------------

export type TabId = "config" | "results" | "windows" | "options";

export interface OptimalWindow {
  window_datetime: string;
  window_hour_utc: number;
  day_offset: number;
  day_label: string;
  hours_from_now: number;
  risk_score: number;
  risk_level: string;
  recommendation: string;
  is_best: boolean;
  rank: number | null;
}

export interface DensityAnalysis {
  total_objects: number;
  debris_count: number;
  satellite_count: number;
  rocket_body_count: number;
  altitude_band?: string;
  shell_volume_km3?: number;
  density_per_1000km3: number;
  risk_level: string;
  data_available?: boolean;
}

export interface CelestrakStatus {
  available: boolean;
  categories: number;
}

export interface SpaceTrackStatus {
  available: boolean;
}
