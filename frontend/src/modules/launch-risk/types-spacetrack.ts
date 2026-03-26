// -- SpaceTrack response types -----------------------------------------------

import type { OMMFields } from "./types-tle";

/** Objet spatial aligné sur SpaceObject.to_dict() backend. */
export interface SpaceTrackObject {
  name: string;
  norad_id: number;
  intl_designator: string;
  object_type: string;
  country: string;
  launch_date: string | null;
  rcs_size: string | null;
  epoch: string | null;
  omm: OMMFields;
}

export interface SpaceTrackObjectsResponse {
  count: number;
  objects: SpaceTrackObject[];
}

export interface SpaceTrackStatusResponse {
  available: boolean;
}
