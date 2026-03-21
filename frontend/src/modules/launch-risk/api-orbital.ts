import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/api/client";
import { launchRiskKeys } from "./keys";
import type { OrbitalDataResponse } from "./types-orbital";
import type { LaunchSite, TargetOrbit } from "@/api/types";

const BASE = "/modules/launch-risk";

// -- Query hooks -------------------------------------------------------------

export function useOrbitalData(
  orbitName?: string,
  altMin?: number,
  altMax?: number,
  limit?: number,
) {
  return useQuery({
    queryKey: launchRiskKeys.orbitalData(orbitName, altMin, altMax, limit),
    queryFn: async () => {
      const params: Record<string, string | number> = {};
      if (orbitName !== undefined) params.orbit_name = orbitName;
      if (altMin !== undefined) params.alt_min = altMin;
      if (altMax !== undefined) params.alt_max = altMax;
      if (limit !== undefined) params.limit = limit;
      const { data } = await apiClient.get<OrbitalDataResponse>(
        `${BASE}/orbital-data`,
        { params },
      );
      return data;
    },
  });
}

export function useSite(name: string | null) {
  return useQuery({
    queryKey: launchRiskKeys.site(name ?? ""),
    queryFn: async () => {
      const { data } = await apiClient.get<LaunchSite>(`${BASE}/sites/${name}`);
      return data;
    },
    enabled: name !== null,
  });
}

export function useOrbit(name: string | null) {
  return useQuery({
    queryKey: launchRiskKeys.orbit(name ?? ""),
    queryFn: async () => {
      const { data } = await apiClient.get<TargetOrbit>(`${BASE}/orbits/${name}`);
      return data;
    },
    enabled: name !== null,
  });
}
