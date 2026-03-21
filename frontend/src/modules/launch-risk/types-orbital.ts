// -- Orbital data response types ---------------------------------------------

export interface OrbitalDataResponse {
  success: boolean;
  objects: Record<string, unknown>[];
  filtered_count: number;
  by_type: Record<string, number>;
}
