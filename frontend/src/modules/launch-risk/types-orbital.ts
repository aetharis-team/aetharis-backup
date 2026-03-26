// -- Orbital data response types ---------------------------------------------

import type { OMMFields } from "./types-tle";

/** Objet orbital (TLE + coordonnées) aligné sur le backend. */
export interface OrbitalObject {
  name: string;
  norad_id: number;
  intl_designator: string;
  epoch: string | null;
  object_type: string | null;
  country: string | null;
  omm: OMMFields;
  /** km */
  alt_km: number;
  /** deg */
  lat: number;
  /** deg */
  lon: number;
}

export interface OrbitalDataResponse {
  success: boolean;
  objects: OrbitalObject[];
  filtered_count: number;
  by_type: Record<string, number>;
}
