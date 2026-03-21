// -- Frontend-only request params (not in OpenAPI) ---------------------------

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

// -- Frontend-only response extensions ---------------------------------------

export interface CatalogInfo {
  name: string;
  description: string;
  bands: string[];
  wavelength: string;
  coverage: string;
}

// -- UI types ----------------------------------------------------------------

export type TabId = "search" | "explore" | "anomalies" | "history" | "diagrams" | "options";
export type AnomalyType = "photometric" | "astrometric" | "color" | "missing";
export type AnomalySeverity = "high" | "medium" | "low";
export type InterpretStep = "analyzing" | "resolving" | "ready";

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
