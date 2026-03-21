// -- SpaceTrack response types -----------------------------------------------

export interface SpaceTrackObjectsResponse {
  count: number;
  objects: Record<string, unknown>[];
}

export interface SpaceTrackStatusResponse {
  available: boolean;
}
