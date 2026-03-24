import { apiClient } from "@/api/client";
import type {
  RuleCreate,
  RuleUpdate,
  ScanRequest,
  StatusUpdateRequest,
  RuleResponse,
  POIResponse,
  POIListResponse,
  ScanResponse,
  StatsResponse,
  InterpretResponse,
  BatchPOICreate,
  BatchCreateResponse,
} from "@/api/types";

const BASE = "/modules/discovery-engine";

export async function fetchRules(): Promise<RuleResponse[]> {
  const { data } = await apiClient.get<RuleResponse[]>(`${BASE}/rules`);
  return data;
}

export async function fetchPOIs(
  filters?: Record<string, unknown>,
): Promise<POIListResponse> {
  const { data } = await apiClient.get<POIListResponse>(`${BASE}/pois`, {
    params: filters,
  });
  return data;
}

export async function fetchPOI(id: string): Promise<POIResponse> {
  const { data } = await apiClient.get<POIResponse>(`${BASE}/pois/${id}`);
  return data;
}

export async function fetchStats(): Promise<StatsResponse> {
  const { data } = await apiClient.get<StatsResponse>(`${BASE}/stats`);
  return data;
}

export async function createScan(req: ScanRequest): Promise<ScanResponse> {
  const { data } = await apiClient.post<ScanResponse>(`${BASE}/scan`, req);
  return data;
}

export async function createRule(body: RuleCreate): Promise<RuleResponse> {
  const { data } = await apiClient.post<RuleResponse>(`${BASE}/rules`, body);
  return data;
}

export async function updateRule(
  ruleId: string,
  body: RuleUpdate,
): Promise<RuleResponse> {
  const { data } = await apiClient.patch<RuleResponse>(
    `${BASE}/rules/${ruleId}`,
    body,
  );
  return data;
}

export async function toggleRule(
  ruleId: string,
): Promise<{ enabled: boolean }> {
  const { data } = await apiClient.post<{ enabled: boolean }>(
    `${BASE}/rules/${ruleId}/toggle`,
  );
  return data;
}

export async function deleteRule(ruleId: string): Promise<void> {
  await apiClient.delete(`${BASE}/rules/${ruleId}`);
}

export async function deletePOI(poiId: string): Promise<void> {
  await apiClient.delete(`${BASE}/pois/${poiId}`);
}

export async function updatePOIStatus(
  poiId: string,
  body: StatusUpdateRequest,
): Promise<{ success: boolean }> {
  const { data } = await apiClient.post<{ success: boolean }>(
    `${BASE}/pois/${poiId}/status`,
    body,
  );
  return data;
}

export async function interpretPOI(
  poiId: string,
): Promise<InterpretResponse> {
  const { data } = await apiClient.post<InterpretResponse>(
    `${BASE}/pois/${poiId}/interpret`,
  );
  return data;
}

export async function batchCreatePOIs(
  body: BatchPOICreate,
): Promise<BatchCreateResponse> {
  const { data } = await apiClient.post<BatchCreateResponse>(
    `${BASE}/pois/batch`,
    body,
  );
  return data;
}

