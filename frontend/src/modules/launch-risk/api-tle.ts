import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/api/client";
import { launchRiskKeys } from "./keys";
import type { TLECategoriesResponse, TLEDataResponse } from "./types-tle";

const BASE = "/modules/launch-risk";

// -- Query hooks -------------------------------------------------------------

export function useTLECategories() {
  return useQuery({
    queryKey: launchRiskKeys.tleCategories(),
    queryFn: async () => {
      const { data } = await apiClient.get<TLECategoriesResponse>(
        `${BASE}/tle/categories`,
      );
      return data;
    },
  });
}

export function useTLEData(category: string | null, limit?: number) {
  return useQuery({
    queryKey: launchRiskKeys.tleData(category ?? "", limit),
    queryFn: async () => {
      const params: Record<string, number> = {};
      if (limit !== undefined) params.limit = limit;
      const { data } = await apiClient.get<TLEDataResponse>(
        `${BASE}/tle/${category}`,
        { params },
      );
      return data;
    },
    enabled: category !== null,
  });
}
