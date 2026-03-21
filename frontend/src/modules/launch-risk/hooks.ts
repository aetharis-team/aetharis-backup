import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchSites,
  fetchSite,
  fetchOrbits,
  fetchOrbit,
  fetchDataSources,
  fetchAssessmentHistory,
  fetchAssessmentDetail,
  assessRisk,
  deleteAssessment,
  fetchOrbitalData,
  fetchSpaceTrackObjects,
  fetchSpaceTrackStatus,
  fetchTLECategories,
  fetchTLEData,
} from "./api";
import { launchRiskKeys } from "./keys";
import type { RiskAssessmentRequest } from "@/api/types";

export function useSites() {
  return useQuery({
    queryKey: launchRiskKeys.sites(),
    queryFn: fetchSites,
  });
}

export function useSite(name: string | null) {
  return useQuery({
    queryKey: launchRiskKeys.site(name ?? ""),
    queryFn: () => fetchSite(name!),
    enabled: name !== null,
  });
}

export function useOrbits() {
  return useQuery({
    queryKey: launchRiskKeys.orbits(),
    queryFn: fetchOrbits,
  });
}

export function useOrbit(name: string | null) {
  return useQuery({
    queryKey: launchRiskKeys.orbit(name ?? ""),
    queryFn: () => fetchOrbit(name!),
    enabled: name !== null,
  });
}

export function useDataSources() {
  return useQuery({
    queryKey: launchRiskKeys.dataSources(),
    queryFn: fetchDataSources,
  });
}

export function useAssessmentHistory() {
  return useQuery({
    queryKey: launchRiskKeys.history(),
    queryFn: fetchAssessmentHistory,
  });
}

export function useAssessmentDetail(id: string | null) {
  return useQuery({
    queryKey: launchRiskKeys.assessment(id ?? ""),
    queryFn: () => fetchAssessmentDetail(id!),
    enabled: id !== null,
  });
}

export function useAssessRisk() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (req: RiskAssessmentRequest) => assessRisk(req),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: launchRiskKeys.history() });
    },
    meta: { handlesError: true },
  });
}

export function useDeleteAssessment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteAssessment(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: launchRiskKeys.history() });
    },
    meta: { handlesError: true },
  });
}

export function useOrbitalData(
  orbitName?: string,
  altMin?: number,
  altMax?: number,
  limit?: number,
) {
  return useQuery({
    queryKey: launchRiskKeys.orbitalData(orbitName, altMin, altMax, limit),
    queryFn: () => fetchOrbitalData(orbitName, altMin, altMax, limit),
  });
}

export function useSpaceTrackObjects(limit?: number) {
  return useQuery({
    queryKey: launchRiskKeys.spaceTrackObjects(limit),
    queryFn: () => fetchSpaceTrackObjects(limit),
  });
}

export function useSpaceTrackStatus() {
  return useQuery({
    queryKey: launchRiskKeys.spaceTrackStatus(),
    queryFn: fetchSpaceTrackStatus,
  });
}

export function useTLECategories() {
  return useQuery({
    queryKey: launchRiskKeys.tleCategories(),
    queryFn: fetchTLECategories,
  });
}

export function useTLEData(category: string | null, limit?: number) {
  return useQuery({
    queryKey: launchRiskKeys.tleData(category ?? "", limit),
    queryFn: () => fetchTLEData(category!, limit),
    enabled: category !== null,
  });
}
