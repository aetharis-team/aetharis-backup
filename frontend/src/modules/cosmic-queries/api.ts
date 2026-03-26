import { apiClient } from "@/api/client";
import type {
  AnomalyRequest,
  SavedQueryCreate,
  InterpretQueryRequest,
  InterpretQueryResponse,
  QueryResponse,
  CatalogsResponse,
  ObjectResolveResponse,
  AnomalyResponse,
  InterpretAnomalyResponse,
  LLMStatusResponse,
  QueryHistoryEntry,
  SavedQueryEntry,
  SEDRequest,
  SEDResponse,
} from "@/api/types";
import type { QueryParams, CrossmatchParams } from "./types";

const BASE = "/modules/cosmic-queries";

export async function fetchCatalogs(): Promise<CatalogsResponse> {
  const { data } = await apiClient.get<CatalogsResponse>(`${BASE}/catalogs`);
  return data;
}

export async function fetchQueryCatalog(params: QueryParams): Promise<QueryResponse> {
  const { catalogs, ...rest } = params;
  if (catalogs.length === 1) {
    const { data } = await apiClient.get<QueryResponse>(
      `${BASE}/query/${catalogs[0]}`,
      { params: rest },
    );
    return data;
  }
  const { data } = await apiClient.get<QueryResponse>(`${BASE}/query/multi`, {
    params: { ...rest, catalogs },
  });
  return data;
}

export async function fetchCrossmatch(params: CrossmatchParams): Promise<QueryResponse> {
  const { data } = await apiClient.get<QueryResponse>(`${BASE}/crossmatch`, {
    params,
  });
  return data;
}

export async function fetchResolveObject(name: string): Promise<ObjectResolveResponse> {
  const { data } = await apiClient.get<ObjectResolveResponse>(
    `${BASE}/resolve/${encodeURIComponent(name)}`,
  );
  return data;
}

export async function fetchLLMStatus(): Promise<LLMStatusResponse> {
  const { data } = await apiClient.get<LLMStatusResponse>(`${BASE}/llm/status`);
  return data;
}

export async function fetchHistory(): Promise<QueryHistoryEntry[]> {
  const { data } = await apiClient.get<QueryHistoryEntry[]>(`${BASE}/history`);
  return data;
}

export async function fetchSavedQueries(): Promise<SavedQueryEntry[]> {
  const { data } = await apiClient.get<SavedQueryEntry[]>(`${BASE}/saved-queries`);
  return data;
}

export async function interpretQuery(req: InterpretQueryRequest): Promise<InterpretQueryResponse> {
  const { data } = await apiClient.post<InterpretQueryResponse>(
    `${BASE}/query/interpret`,
    req,
  );
  return data;
}

export async function detectAnomalies(req: AnomalyRequest): Promise<AnomalyResponse> {
  const { data } = await apiClient.post<AnomalyResponse>(`${BASE}/anomalies`, req);
  return data;
}

export async function interpretAnomaly(anomaly: Record<string, unknown>): Promise<InterpretAnomalyResponse> {
  const { data } = await apiClient.post<InterpretAnomalyResponse>(
    `${BASE}/anomalies/interpret`,
    { anomaly },
  );
  return data;
}

export async function toggleFavorite(entryId: string): Promise<{ is_favorite: boolean }> {
  const { data } = await apiClient.post<{ is_favorite: boolean }>(
    `${BASE}/history/${entryId}/favorite`,
  );
  return data;
}

export async function saveQuery(body: SavedQueryCreate): Promise<SavedQueryEntry> {
  const { data } = await apiClient.post<SavedQueryEntry>(
    `${BASE}/saved-queries`,
    body,
  );
  return data;
}

export async function deleteHistoryEntry(entryId: string): Promise<void> {
  await apiClient.delete(`${BASE}/history/${entryId}`);
}

export async function renameHistoryEntry(id: string, display_label: string): Promise<QueryHistoryEntry> {
  const { data } = await apiClient.patch<QueryHistoryEntry>(
    `${BASE}/history/${id}`,
    { display_label },
  );
  return data;
}

export async function createSED(req: SEDRequest): Promise<SEDResponse> {
  const { data } = await apiClient.post<SEDResponse>(`${BASE}/sed`, req);
  return data;
}

export async function deleteSavedQuery(queryId: string): Promise<void> {
  await apiClient.delete(`${BASE}/saved-queries/${queryId}`);
}

export interface ExportParams {
  format: "votable" | "csv";
  catalog_name: string;
  ra: number;
  dec: number;
  radius: number;
}

export async function fetchExport(params: ExportParams): Promise<Blob> {
  const { format, ...queryParams } = params;
  const { data } = await apiClient.get<Blob>(`${BASE}/export/${format}`, {
    params: queryParams,
    responseType: "blob",
  });
  return data;
}
