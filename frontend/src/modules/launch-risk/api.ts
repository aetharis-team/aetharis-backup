import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/api/client";
import type {
  RiskAssessmentRequest,
  RiskAssessmentResponse,
  AssessmentDetailResponse,
  LaunchSitesResponse,
  TargetOrbitsResponse,
  DataSourcesStatusResponse,
  AssessmentHistoryResponse,
} from "./types";

// -- Query key factory -------------------------------------------------------

export const launchRiskKeys = {
  all: ["launch-risk"] as const,
  sites: () => [...launchRiskKeys.all, "sites"] as const,
  orbits: () => [...launchRiskKeys.all, "orbits"] as const,
  dataSources: () => [...launchRiskKeys.all, "data-sources"] as const,
  history: () => [...launchRiskKeys.all, "history"] as const,
  assessment: (id: string) => [...launchRiskKeys.all, "assessment", id] as const,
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

export function useAssessmentHistory() {
  return useQuery({
    queryKey: launchRiskKeys.history(),
    queryFn: async () => {
      const { data } = await apiClient.get<AssessmentHistoryResponse>(`${BASE}/assessments`);
      return data;
    },
  });
}

export function useAssessmentDetail(id: string | null) {
  return useQuery({
    queryKey: launchRiskKeys.assessment(id ?? ""),
    queryFn: async () => {
      const { data } = await apiClient.get<AssessmentDetailResponse>(`${BASE}/assessments/${id}`);
      return data;
    },
    enabled: id !== null,
  });
}

// -- Mutation hooks ----------------------------------------------------------

export function useAssessRisk() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (req: RiskAssessmentRequest) => {
      const { data } = await apiClient.post<RiskAssessmentResponse>(`${BASE}/assess`, req);
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: launchRiskKeys.history() });
    },
    meta: { handlesError: true },
  });
}

export function useDeleteAssessment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await apiClient.delete(`${BASE}/assessments/${id}`);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: launchRiskKeys.history() });
    },
    meta: { handlesError: true },
  });
}
