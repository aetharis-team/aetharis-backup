import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchUsers,
  updateUserRole,
  fetchUserUsage,
  fetchPipelineStatus,
  fetchPipelineHistory,
  triggerPipeline,
  fetchSourceHealth,
  fetchCacheStats,
  fetchGdprPendingDeletions,
  purgeUser,
  clearCache,
  type CacheSource,
} from "./api";
import { adminKeys } from "./keys";

export function useUsers(params?: { role?: string; limit?: number; offset?: number }) {
  return useQuery({
    queryKey: adminKeys.users(params),
    queryFn: () => fetchUsers(params),
  });
}

export function useUpdateUserRole() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: string }) =>
      updateUserRole(userId, role),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: adminKeys.users() });
    },
  });
}

export function useUserUsage(userId: string) {
  return useQuery({
    queryKey: adminKeys.usage(userId),
    queryFn: () => fetchUserUsage(userId),
    enabled: !!userId,
  });
}

export function usePipelineStatus() {
  return useQuery({
    queryKey: adminKeys.pipelineStatus(),
    queryFn: fetchPipelineStatus,
    refetchInterval: 30_000,
  });
}

export function usePipelineHistory(params?: { source?: string; limit?: number; offset?: number }) {
  return useQuery({
    queryKey: adminKeys.pipelineHistory(params),
    queryFn: () => fetchPipelineHistory(params),
  });
}

export function useTriggerPipeline() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (jobId: string) => triggerPipeline(jobId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: adminKeys.pipelineStatus() });
      void queryClient.invalidateQueries({ queryKey: adminKeys.pipelineHistory() });
    },
  });
}

export function useSourceHealth() {
  return useQuery({
    queryKey: adminKeys.sourceHealth(),
    queryFn: fetchSourceHealth,
  });
}

export function useCacheStats() {
  return useQuery({
    queryKey: adminKeys.cacheStats(),
    queryFn: fetchCacheStats,
  });
}

export function useGdprPendingDeletions() {
  return useQuery({
    queryKey: adminKeys.gdprPendingDeletions(),
    queryFn: fetchGdprPendingDeletions,
  });
}

export function usePurgeUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) => purgeUser(userId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: adminKeys.gdprPendingDeletions() });
      void queryClient.invalidateQueries({ queryKey: adminKeys.users() });
    },
  });
}

export function useClearCache() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (source: CacheSource) => clearCache(source),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: adminKeys.cacheStats() });
    },
  });
}
