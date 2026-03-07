// -- UI types ----------------------------------------------------------------

export type TabId = "config" | "results" | "windows" | "options";

// -- Request types -----------------------------------------------------------

export interface RiskAssessmentRequest {
  launch_site: string;
  target_orbit: string;
  launch_datetime?: string; // ISO 8601
}

// -- Component schemas -------------------------------------------------------

export interface RiskFactors {
  debris_density: number;
  collision_probability: number;
  conjunction_events: number;
  orbital_congestion: number;
  temporal: number;
  total: number;
}

export interface HighRiskObject {
  norad_id: number;
  name: string;
  distance_km: number;
  risk_level: string;
  object_type?: string;
}

export interface LaunchSite {
  name: string;
  lat: number;
  lon: number;
  country: string;
  operator: string;
  description: string;
}

export interface TargetOrbit {
  name: string;
  alt_min: number;
  alt_max: number;
  typical_inc: number;
  description: string;
  use_cases: string[];
}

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

// -- Response types ----------------------------------------------------------

export interface RiskAssessmentResponse {
  overall_score: number;
  risk_level: string;
  success_probability: number; // 0-100 (percentage from backend)
  collision_probability: number;
  conjunction_events: number;
  risk_factors: RiskFactors;
  high_risk_objects: HighRiskObject[];
  recommendations: string[];
  optimal_windows: OptimalWindow[];
  density_analysis: DensityAnalysis;
  data_warnings?: string[];
}

export interface LaunchSitesResponse {
  sites: LaunchSite[];
  count: number;
}

export interface TargetOrbitsResponse {
  orbits: TargetOrbit[];
  count: number;
}

export interface DataSourcesStatusResponse {
  celestrak: Record<string, unknown>;
  spacetrack: Record<string, unknown>;
}
