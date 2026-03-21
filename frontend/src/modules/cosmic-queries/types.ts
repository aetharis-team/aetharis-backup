// -- Request types -----------------------------------------------------------

export interface QueryParams {
  ra: number;
  dec: number;
  radius: number;
  limit: number;
  offset: number;
  catalogs: string[];
}

export interface CrossmatchParams {
  ra: number;
  dec: number;
  radius: number;
  limit: number;
  offset: number;
  max_sep_arcsec: number;
  include_2mass: boolean;
  include_sdss: boolean;
  include_allwise: boolean;
  include_panstarrs: boolean;
  include_galex: boolean;
  include_apass: boolean;
  include_hipparcos: boolean;
}

export type CrossmatchOpts = Omit<CrossmatchParams, "ra" | "dec" | "radius" | "limit" | "offset">;

export const defaultCrossmatchOptions: CrossmatchOpts = {
  max_sep_arcsec: 2.0,
  include_2mass: true,
  include_sdss: false,
  include_allwise: false,
  include_panstarrs: false,
  include_galex: false,
  include_apass: false,
  include_hipparcos: false,
};

export const crossmatchCatalogLabels: Record<string, string> = {
  include_2mass: "2MASS",
  include_sdss: "SDSS",
  include_allwise: "AllWISE",
  include_panstarrs: "Pan-STARRS",
  include_galex: "GALEX",
  include_apass: "APASS",
  include_hipparcos: "Hipparcos",
};

export interface AnomalyRequest {
  data: Record<string, unknown>[];
  sigma_threshold?: number;
  detect_photometric?: boolean;
  detect_astrometric?: boolean;
  detect_color?: boolean;
  detect_missing?: boolean;
}

export interface SavedQueryCreate {
  name: string;
  description?: string;
  query_params: Record<string, unknown>;
}

// -- Response types ----------------------------------------------------------

export interface QueryResponse {
  success: boolean;
  count: number;
  data: Record<string, unknown>[];
  message?: string;
  catalog?: string;
}

export interface CatalogInfo {
  name: string;
  description: string;
  bands: string[];
  wavelength: string;
  coverage: string;
}

export interface CatalogsResponse {
  catalogs: Record<string, CatalogInfo>;
}

export interface ObjectResolveResponse {
  name: string;
  ra: number;
  dec: number;
}

export interface AnomalyResponse {
  success: boolean;
  total_sources: number;
  sources_with_anomalies: number;
  total_anomalies: number;
  anomaly_rate: number;
  by_type: Record<string, number>;
  by_severity: Record<string, number>;
  top_anomalies: Record<string, unknown>[];
  source_anomalies: Record<string, unknown>;
}

export interface InterpretAnomalyResponse {
  success: boolean;
  interpretation?: string;
  error?: string;
}

export interface LLMStatusResponse {
  available: boolean;
  provider?: string;
  model?: string;
  error?: string;
}

export interface QueryHistoryEntry {
  id: string;
  catalog_type: string;
  catalog_name: string;
  query_params: Record<string, unknown>;
  result_count: number;
  result_summary?: Record<string, unknown>;
  display_label: string;
  is_favorite: boolean;
  created_at: string;
}

export interface SavedQueryEntry {
  id: string;
  name: string;
  description?: string;
  query_params: Record<string, unknown>;
  created_at: string;
  updated_at?: string;
}

// -- Natural language interpretation -----------------------------------------

export interface InterpretQueryRequest {
  query: string;
  context?: Record<string, unknown>;
}

export interface InterpretQueryResponse {
  success: boolean;
  intent?: string;
  object_name?: string;
  ra?: number;
  dec?: number;
  radius_deg?: number;
  catalogs?: string[];
  resolved_coords?: { ra: number; dec: number };
  adql?: string;
  error?: string;
}

export type InterpretStep = "analyzing" | "resolving" | "ready";

// -- UI types ----------------------------------------------------------------

export type TabId = "search" | "explore" | "anomalies" | "history" | "diagrams" | "options";
export type AnomalyType = "photometric" | "astrometric" | "color" | "missing";
export type AnomalySeverity = "high" | "medium" | "low";

// -- Aladin Lite / Sky View types -------------------------------------------

export interface AladinSourceData {
  source_id: string;
  ra: number;
  dec: number;
  [key: string]: unknown;
}

export interface SourceAnomalyInfo {
  score: number;
  severity: AnomalySeverity;
  anomaly_count: number;
}

export type SurveyId =
  | "P/DSS2/color"
  | "P/2MASS/color"
  | "P/allWISE/color"
  | "P/SDSS9/color"
  | "P/PanSTARRS/DR1/color-z-zg-g";

export type ProjectionId = "SIN" | "TAN" | "AIT" | "MOL" | "MER";

// -- HR Diagram types -------------------------------------------------------

export interface HRDataPoint {
  bp_rp: number;
  abs_mag: number;
  source_id?: string;
  spectral_type?: string;
  anomaly_severity?: AnomalySeverity;
}

export interface HRReferenceData {
  grid: number[][];
  xRange: [number, number];
  yRange: [number, number];
}

// -- Scatter / Diagram types ------------------------------------------------

export interface ScatterDataPoint {
  source_id: string;
  x: number;
  y: number;
  anomaly_severity?: "high" | "medium" | "low" | null;
  [key: string]: unknown;
}

export type InteractionMode = "pan" | "select";

export interface DiagramPreset {
  id: string;
  label: string;
  xField: string;
  yField: string;
  xLabel: string;
  yLabel: string;
  invertY?: boolean;
  requiredBands: string[];
}

export type DiagramType = "hr" | "colourColour" | "histogram" | "sed";

// -- SED types ---------------------------------------------------------------

export interface SEDMagnitude {
  band: string;
  value: number;
  error?: number | null;
}

export interface SEDRequest {
  magnitudes: SEDMagnitude[];
  teff?: number;
}

export interface SEDResponse {
  wavelengths_um: number[];
  fluxes_jy: number[];
  errors_jy: (number | null)[];
  bands: string[];
  blackbody_wavelengths_um?: number[];
  blackbody_fluxes_jy?: number[];
}

