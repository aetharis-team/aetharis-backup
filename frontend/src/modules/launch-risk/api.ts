import { apiClient } from "@/api/client";
import type {
  RiskAssessmentRequest,
  RiskAssessmentResponse,
  AssessmentDetailResponse,
  LaunchSitesResponse,
  TargetOrbitsResponse,
  DataSourcesStatusResponse,
  AssessmentHistoryResponse,
  LaunchSite,
  TargetOrbit,
} from "@/api/types";
import type { OrbitalDataResponse } from "./types-orbital";
import type {
  SpaceTrackObjectsResponse,
  SpaceTrackStatusResponse,
} from "./types-spacetrack";
import type { TLECategoriesResponse, TLEDataResponse } from "./types-tle";

const BASE = "/modules/launch-risk";

export async function fetchSites(): Promise<LaunchSitesResponse> {
  const { data } = await apiClient.get<LaunchSitesResponse>(`${BASE}/sites`);
  return data;
}

export async function fetchSite(name: string): Promise<LaunchSite> {
  const { data } = await apiClient.get<LaunchSite>(`${BASE}/sites/${name}`);
  return data;
}

export async function fetchOrbits(): Promise<TargetOrbitsResponse> {
  const { data } = await apiClient.get<TargetOrbitsResponse>(`${BASE}/orbits`);
  return data;
}

export async function fetchOrbit(name: string): Promise<TargetOrbit> {
  const { data } = await apiClient.get<TargetOrbit>(`${BASE}/orbits/${name}`);
  return data;
}

export async function fetchDataSources(): Promise<DataSourcesStatusResponse> {
  const { data } = await apiClient.get<DataSourcesStatusResponse>(
    `${BASE}/data-sources/status`,
  );
  return data;
}

export async function fetchAssessmentHistory(): Promise<AssessmentHistoryResponse> {
  const { data } = await apiClient.get<AssessmentHistoryResponse>(
    `${BASE}/assessments`,
  );
  return data;
}

export async function fetchAssessmentDetail(
  id: string,
): Promise<AssessmentDetailResponse> {
  const { data } = await apiClient.get<AssessmentDetailResponse>(
    `${BASE}/assessments/${id}`,
  );
  return data;
}

export async function assessRisk(
  req: RiskAssessmentRequest,
): Promise<RiskAssessmentResponse> {
  const { data } = await apiClient.post<RiskAssessmentResponse>(
    `${BASE}/assess`,
    req,
  );
  return data;
}

export async function deleteAssessment(id: string): Promise<void> {
  await apiClient.delete(`${BASE}/assessments/${id}`);
}

export async function fetchOrbitalData(
  orbitName?: string,
  altMin?: number,
  altMax?: number,
  limit?: number,
): Promise<OrbitalDataResponse> {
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
}

export async function fetchSpaceTrackObjects(
  limit?: number,
): Promise<SpaceTrackObjectsResponse> {
  const params: Record<string, number> = {};
  if (limit !== undefined) params.limit = limit;
  const { data } = await apiClient.get<SpaceTrackObjectsResponse>(
    `${BASE}/spacetrack/objects`,
    { params },
  );
  return data;
}

export async function fetchSpaceTrackStatus(): Promise<SpaceTrackStatusResponse> {
  const { data } = await apiClient.get<SpaceTrackStatusResponse>(
    `${BASE}/spacetrack/status`,
  );
  return data;
}

export async function fetchTLECategories(): Promise<TLECategoriesResponse> {
  const { data } = await apiClient.get<TLECategoriesResponse>(
    `${BASE}/tle/categories`,
  );
  return data;
}

export async function fetchTLEData(
  category: string,
  limit?: number,
): Promise<TLEDataResponse> {
  const params: Record<string, number> = {};
  if (limit !== undefined) params.limit = limit;
  const { data } = await apiClient.get<TLEDataResponse>(
    `${BASE}/tle/${category}`,
    { params },
  );
  return data;
}
