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
