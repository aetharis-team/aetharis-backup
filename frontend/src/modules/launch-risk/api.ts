import { useQuery, useMutation } from "@tanstack/react-query";
import { apiClient } from "@/api/client";
import type {
  RiskAssessmentRequest,
  RiskAssessmentResponse,
  LaunchSitesResponse,
  TargetOrbitsResponse,
  DataSourcesStatusResponse,
} from "./types";

// -- Query key factory -------------------------------------------------------

export const launchRiskKeys = {
  all: ["launch-risk"] as const,
  sites: () => [...launchRiskKeys.all, "sites"] as const,
  orbits: () => [...launchRiskKeys.all, "orbits"] as const,
  dataSources: () => [...launchRiskKeys.all, "data-sources"] as const,
};

const BASE = "/modules/launch-risk";

// -- Query hooks -------------------------------------------------------------

export function useSites() {
  return useQuery({
    queryKey: launchRiskKeys.sites(),
    queryFn: async () => {
      const { data } = await apiClient.get<LaunchSitesResponse>(`${BASE}/sites`);
      return data;
    },
  });
}

export function useOrbits() {
  return useQuery({
    queryKey: launchRiskKeys.orbits(),
    queryFn: async () => {
      const { data } = await apiClient.get<TargetOrbitsResponse>(`${BASE}/orbits`);
      return data;
    },
  });
}

export function useDataSources() {
  return useQuery({
    queryKey: launchRiskKeys.dataSources(),
    queryFn: async () => {
      const { data } = await apiClient.get<DataSourcesStatusResponse>(`${BASE}/data-sources/status`);
      return data;
    },
  });
}

// -- Mutation hooks ----------------------------------------------------------

export function useAssessRisk() {
  return useMutation({
    mutationFn: async (req: RiskAssessmentRequest) => {
      const { data } = await apiClient.post<RiskAssessmentResponse>(`${BASE}/assess`, req);
      return data;
    },
  });
}
