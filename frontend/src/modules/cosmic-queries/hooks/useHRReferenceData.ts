import { useQuery } from "@tanstack/react-query";
import type { HRReferenceData } from "../types";

export function useHRReferenceData() {
  return useQuery({
    queryKey: ["hr-reference-data"],
    queryFn: async () => {
      // TODO(F-382): uses fetch() directly for static asset instead of apiClient
      // Static assets don't need auth headers or base URL from apiClient.
      const response = await fetch("/data/hr-reference.json");
      if (!response.ok) {
        throw new Error(`Failed to load HR reference data: ${response.status}`);
      }
      return response.json() as Promise<HRReferenceData>;
    },
    staleTime: Infinity,
  });
}
