// -- TLE response types ------------------------------------------------------

export interface TLECategoriesResponse {
  categories: Record<string, string>;
}

export interface TLEDataResponse {
  category: string;
  count: number;
  satellites: Record<string, unknown>[];
  warning?: string;
}
