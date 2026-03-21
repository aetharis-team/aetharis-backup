// -- UI types ----------------------------------------------------------------

export type TabId = "globe" | "tracked" | "views";

// -- Component schemas -------------------------------------------------------

export interface CameraPosition {
  longitude: number;
  latitude: number;
  height: number;
}

// -- Request types -----------------------------------------------------------

export interface CZMLGenerateRequest {
  norad_ids?: number[];
  category?: string;
  propagation_minutes?: number;
  step_seconds?: number;
  max_objects?: number;
  altitude_min?: number;
  altitude_max?: number;
  object_type?: string;
  source?: string;
}

export interface TrackedObjectCreate {
  norad_id: number;
  custom_label?: string;
  custom_color?: string;
  notes?: string;
  is_favorite?: boolean;
}

export interface TrackedObjectUpdate {
  custom_label?: string;
  custom_color?: string;
  notes?: string;
  is_favorite?: boolean;
}

export interface SavedViewCreate {
  name: string;
  description?: string;
  camera_position: CameraPosition;
  camera_orientation?: Record<string, unknown>;
  tracked_object_ids?: number[];
  filters?: Record<string, unknown>;
}

export interface SavedViewUpdate {
  name?: string;
  description?: string;
  camera_position?: CameraPosition;
  camera_orientation?: Record<string, unknown>;
  tracked_object_ids?: number[];
  filters?: Record<string, unknown>;
  is_default?: boolean;
}

// -- Response types ----------------------------------------------------------

export interface CZMLResponse {
  czml: Record<string, unknown>[];
  object_count: number;
}

export interface OrbitalInfoResponse {
  norad_id: number;
  inclination_deg: number | null;
  eccentricity: number | null;
  period_minutes: number | null;
  altitude_km_approx: number | null;
  orbit_type: string | null;
  raan_deg: number | null;
  arg_perigee_deg: number | null;
  mean_motion_rev_day: number | null;
  error: string | null;
}

export interface TrackedObjectResponse {
  id: string;
  norad_id: number;
  custom_label: string | null;
  custom_color: string | null;
  notes: string | null;
  is_favorite: boolean;
  created_at: string;
}

export interface SavedViewResponse {
  id: string;
  name: string;
  description: string | null;
  camera_position: CameraPosition;
  camera_orientation: Record<string, unknown> | null;
  tracked_object_ids: number[] | null;
  is_default: boolean;
  created_at: string;
  updated_at: string | null;
}

export interface GroundTrackPoint {
  lat: number;
  lon: number;
  alt_km: number;
  time: string;
}

export interface GroundTrackResponse {
  norad_id: number;
  points: GroundTrackPoint[];
  duration_minutes: number;
}

export interface GroundTrackSettings {
  showGroundTrack: boolean;
  show3DTrack: boolean;
  durationMinutes: number;
  stepSeconds: number;
}
