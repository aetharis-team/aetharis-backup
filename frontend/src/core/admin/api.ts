import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/api/client";
import type {
  PipelineJobStatusResponse,
  PipelineHistoryResponse,
  PipelineRunResponse,
  DataSourceHealthResponse,
  CacheStatsResponse,
  UserListResponse,
  ModuleUsageResponse,
  PendingDeletionsResponse,
} from "@/api/types";

// -- Query key factory --------------------------------------------------------

export const adminKeys = {
  all: ["admin"] as const,
  users: (params?: { role?: string; limit?: number; offset?: number }) =>
    [...adminKeys.all, "users", params] as const,
  usage: (userId: string) => [...adminKeys.all, "usage", userId] as const,
  pipelineStatus: () => [...adminKeys.all, "pipeline-status"] as const,
  pipelineHistory: (params?: { source?: string; limit?: number; offset?: number }) =>
    [...adminKeys.all, "pipeline-history", params] as const,
  sourceHealth: () => [...adminKeys.all, "source-health"] as const,
  cacheStats: () => [...adminKeys.all, "cache-stats"] as const,
  gdprPendingDeletions: () => [...adminKeys.all, "gdpr-pending-deletions"] as const,
};

const BASE = "/admin";

// -- User hooks ---------------------------------------------------------------

export function useUsers(params?: { role?: string; limit?: number; offset?: number }) {
  return useQuery({
    queryKey: adminKeys.users(params),
    queryFn: async () => {
      const { data } = await apiClient.get<UserListResponse>(`${BASE}/users`, { params });
      return data;
    },
  });
}

export function useUpdateUserRole() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ userId, role }: { userId: string; role: string }) => {
      const { data } = await apiClient.patch(`${BASE}/users/${userId}/role`, { role });
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: adminKeys.users() });
    },
  });
}

export function useUserUsage(userId: string) {
  return useQuery({
    queryKey: adminKeys.usage(userId),
    queryFn: async () => {
      const { data } = await apiClient.get<ModuleUsageResponse>(`${BASE}/usage/${userId}`);
      return data;
    },
    enabled: !!userId,
  });
}

// -- Pipeline hooks -----------------------------------------------------------

export function usePipelineStatus() {
  return useQuery({
    queryKey: adminKeys.pipelineStatus(),
    queryFn: async () => {
      const { data } = await apiClient.get<PipelineJobStatusResponse[]>(`${BASE}/pipeline/status`);
      return data;
    },
    refetchInterval: 30_000,
  });
}

export function usePipelineHistory(params?: { source?: string; limit?: number; offset?: number }) {
  return useQuery({
    queryKey: adminKeys.pipelineHistory(params),
    queryFn: async () => {
      const { data } = await apiClient.get<PipelineHistoryResponse>(`${BASE}/pipeline/history`, {
        params,
      });
      return data;
    },
  });
}

export function useTriggerPipeline() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (jobId: string) => {
      const { data } = await apiClient.post<PipelineRunResponse>(`${BASE}/pipeline/trigger/${jobId}`);
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: adminKeys.pipelineStatus() });
      void queryClient.invalidateQueries({ queryKey: adminKeys.pipelineHistory() });
    },
  });
}

// -- Health hooks -------------------------------------------------------------

export function useSourceHealth() {
  return useQuery({
    queryKey: adminKeys.sourceHealth(),
    queryFn: async () => {
      const { data } = await apiClient.get<DataSourceHealthResponse[]>(`${BASE}/health/sources`);
      return data;
    },
  });
}

// -- Cache hooks --------------------------------------------------------------

export function useCacheStats() {
  return useQuery({
    queryKey: adminKeys.cacheStats(),
    queryFn: async () => {
      const { data } = await apiClient.get<CacheStatsResponse>(`${BASE}/cache/stats`);
      return data;
    },
  });
}

export function useClearCache() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (source: string) => {
      await apiClient.post(`${BASE}/cache/clear/${source}`);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: adminKeys.cacheStats() });
    },
  });
}

// -- GDPR hooks ---------------------------------------------------------------

export function useGdprPendingDeletions() {
  return useQuery({
    queryKey: adminKeys.gdprPendingDeletions(),
    queryFn: async () => {
      const { data } = await apiClient.get<PendingDeletionsResponse>(
        `${BASE}/gdpr/pending-deletions`,
      );
      return data;
    },
  });
}

export function usePurgeUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (userId: string) => {
      const { data } = await apiClient.post<{ message: string }>(
        `${BASE}/gdpr/purge/${userId}`,
      );
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: adminKeys.gdprPendingDeletions() });
      void queryClient.invalidateQueries({ queryKey: adminKeys.users() });
    },
  });
}
