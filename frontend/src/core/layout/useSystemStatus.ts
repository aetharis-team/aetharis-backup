import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/api/client";

export interface LLMStatusSummary {
  available: boolean;
  model: string | null;
}

export interface SourceStatusSummary {
  name: string;
  healthy: boolean;
}

export interface SystemStatus {
  api: boolean;
  database: boolean;
  redis: boolean;
  llm: LLMStatusSummary;
  sources: SourceStatusSummary[];
}

export const systemStatusKeys = {
  all: ["system-status"] as const,
  summary: () => [...systemStatusKeys.all, "summary"] as const,
};

export function useSystemStatus() {
  return useQuery({
    queryKey: systemStatusKeys.summary(),
    queryFn: async () => {
      const { data } = await apiClient.get<SystemStatus>("/status/summary");
      return data;
    },
    refetchInterval: 60_000,
    staleTime: 30_000,
  });
}

export function deriveOverallHealth(status: SystemStatus): "ok" | "degraded" | "error" {
  if (!status.database || !status.redis) return "error";
  const anySourceUnhealthy = status.sources.some((s) => !s.healthy);
  if (!status.llm.available || anySourceUnhealthy) return "degraded";
  return "ok";
}
