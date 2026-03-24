import { useQuery } from "@tanstack/react-query";
import { fetchSystemStatus } from "./api";
import type { SystemStatus } from "./api";
import { systemStatusKeys } from "./keys";

export function useSystemStatus() {
  return useQuery({
    queryKey: systemStatusKeys.summary(),
    queryFn: fetchSystemStatus,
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
