// -- UI types ----------------------------------------------------------------

export type TabId = "config" | "results" | "windows" | "options";

// -- Request types -----------------------------------------------------------

export interface RiskAssessmentRequest {
  launch_site: string;
  target_orbit: string;
  launch_datetime?: string; // ISO 8601
  custom_altitude_km?: number;
  custom_inclination_deg?: number;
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
  object_alt_km?: number;
  trajectory_alt_km?: number;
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
  requires_equatorial?: boolean;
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

// -- Recommendation ----------------------------------------------------------

export interface Recommendation {
  key: string;
  text: string;
  urgency: "nominal" | "caution" | "warning" | "critical";
  type: "avoidance" | "monitoring" | "assessment" | "general";
  delta_v_ms?: number;
  timing?: string;
  count?: number;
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
  recommendations: Recommendation[];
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

// -- Detail type (GET /assessments/{id}) ------------------------------------

export interface AssessmentDetailResponse extends RiskAssessmentResponse {
  id: string;
  launch_site: string;
  target_orbit: string;
  created_at: string;
}

// -- History types -----------------------------------------------------------

export interface AssessmentHistoryItem {
  id: string;
  launch_site: string;
  target_orbit: string;
  overall_score: number;
  risk_level: string;
  created_at: string;
}

export interface AssessmentHistoryResponse {
  items: AssessmentHistoryItem[];
  total: number;
}

// -- Data sources types ------------------------------------------------------

export interface CelestrakStatus {
  available: boolean;
  categories: number;
}

export interface SpaceTrackStatus {
  available: boolean;
}

export interface DataSourcesStatusResponse {
  celestrak: CelestrakStatus;
  spacetrack: SpaceTrackStatus;
}
