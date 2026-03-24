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

export async function fetchSystemStatus(): Promise<SystemStatus> {
  const { data } = await apiClient.get<SystemStatus>("/status/summary");
  return data;
}
