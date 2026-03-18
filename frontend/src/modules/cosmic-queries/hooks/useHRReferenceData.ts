import { useQuery } from "@tanstack/react-query";
import type { HRReferenceData } from "../types";

export function useHRReferenceData() {
  return useQuery({
    queryKey: ["hr-reference-data"],
    queryFn: async () => {
      // fetch() intentional for static asset (not API), apiClient adds /api/v1/ prefix
      const response = await fetch("/data/hr-reference.json");
      if (!response.ok) {
        throw new Error(`Failed to load HR reference data: ${response.status}`);
      }
      return response.json() as Promise<HRReferenceData>;
    },
    staleTime: Infinity,
  });
}
