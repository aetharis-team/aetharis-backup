// -- TLE response types ------------------------------------------------------

/** Champs OMM (Orbit Mean-elements Message) alignés sur Satellite.to_dict() backend. */
export interface OMMFields {
  CLASSIFICATION_TYPE: string;
  OBJECT_ID: string;
  EPHEMERIS_TYPE: number;
  ELEMENT_SET_NO: number;
  REV_AT_EPOCH: number;
  /** ISO 8601 */
  EPOCH: string;
  /** deg */
  ARG_OF_PERICENTER: number;
  BSTAR: number;
  ECCENTRICITY: number;
  /** deg */
  INCLINATION: number;
  /** deg */
  MEAN_ANOMALY: number;
  /** rev/day^3 */
  MEAN_MOTION_DDOT: number;
  /** rev/day^2 */
  MEAN_MOTION_DOT: number;
  /** rev/day */
  MEAN_MOTION: number;
  /** deg */
  RA_OF_ASC_NODE: number;
  NORAD_CAT_ID: number;
  // Champs optionnels courants de SpaceTrack
  OBJECT_NAME?: string;
  OBJECT_TYPE?: string;
  COUNTRY_CODE?: string;
  LAUNCH_DATE?: string;
  RCS_SIZE?: string;
}

/** Satellite aligné sur Satellite.to_dict() backend. */
export interface TLESatellite {
  name: string;
  norad_id: number;
  intl_designator: string;
  epoch: string | null;
  object_type: string | null;
  country: string | null;
  omm: OMMFields;
}

export interface TLECategoriesResponse {
  categories: Record<string, string>;
}

export interface TLEDataResponse {
  category: string;
  count: number;
  satellites: TLESatellite[];
  warning?: string;
}
