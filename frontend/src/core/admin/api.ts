import { apiClient } from "@/api/client";
import type {
  PipelineJobStatusResponse,
  PipelineHistoryResponse,
  PipelineRunResponse,
  DataSourceHealthResponse,
  CacheStatsResponse,
  UserListResponse,
  UserResponse,
  ModuleUsageResponse,
  PendingDeletionsResponse,
} from "@/api/types";

const BASE = "/admin";

export async function fetchUsers(
  params?: { role?: string; limit?: number; offset?: number },
): Promise<UserListResponse> {
  const { data } = await apiClient.get<UserListResponse>(`${BASE}/users`, { params });
  return data;
}

export async function updateUserRole(
  userId: string,
  role: string,
): Promise<UserResponse> {
  const { data } = await apiClient.patch<UserResponse>(`${BASE}/users/${userId}/role`, { role });
  return data;
}

export async function fetchUserUsage(userId: string): Promise<ModuleUsageResponse> {
  const { data } = await apiClient.get<ModuleUsageResponse>(`${BASE}/usage/${userId}`);
  return data;
}

export async function fetchPipelineStatus(): Promise<PipelineJobStatusResponse[]> {
  const { data } = await apiClient.get<PipelineJobStatusResponse[]>(`${BASE}/pipeline/status`);
  return data;
}

export async function fetchPipelineHistory(
  params?: { source?: string; limit?: number; offset?: number },
): Promise<PipelineHistoryResponse> {
  const { data } = await apiClient.get<PipelineHistoryResponse>(`${BASE}/pipeline/history`, {
    params,
  });
  return data;
}

export async function triggerPipeline(jobId: string): Promise<PipelineRunResponse> {
  const { data } = await apiClient.post<PipelineRunResponse>(`${BASE}/pipeline/trigger/${jobId}`);
  return data;
}

export async function fetchSourceHealth(): Promise<DataSourceHealthResponse[]> {
  const { data } = await apiClient.get<DataSourceHealthResponse[]>(`${BASE}/health/sources`);
  return data;
}

export async function fetchCacheStats(): Promise<CacheStatsResponse> {
  const { data } = await apiClient.get<CacheStatsResponse>(`${BASE}/cache/stats`);
  return data;
}

export async function fetchGdprPendingDeletions(): Promise<PendingDeletionsResponse> {
  const { data } = await apiClient.get<PendingDeletionsResponse>(
    `${BASE}/gdpr/pending-deletions`,
  );
  return data;
}

export async function purgeUser(userId: string): Promise<{ message: string }> {
  const { data } = await apiClient.post<{ message: string }>(
    `${BASE}/gdpr/purge/${userId}`,
  );
  return data;
}

export type CacheSource = "celestrak" | "spacetrack" | "vizier" | "simbad" | "vsx" | "health";

export async function clearCache(source: CacheSource): Promise<void> {
  await apiClient.post(`${BASE}/cache/clear/${source}`);
}
