import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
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

// -- Query key factory -------------------------------------------------------

export const cosmicQueryKeys = {
  all: ["cosmic-queries"] as const,
  catalogs: () => [...cosmicQueryKeys.all, "catalogs"] as const,
  query: (p: QueryParams) => [...cosmicQueryKeys.all, "query", p] as const,
  crossmatch: (p: CrossmatchParams) => [...cosmicQueryKeys.all, "crossmatch", p] as const,
  resolve: (name: string) => [...cosmicQueryKeys.all, "resolve", name] as const,
  llmStatus: () => [...cosmicQueryKeys.all, "llm-status"] as const,
  history: () => [...cosmicQueryKeys.all, "history"] as const,
  savedQueries: () => [...cosmicQueryKeys.all, "saved-queries"] as const,
};

const BASE = "/modules/cosmic-queries";

// -- Query hooks -------------------------------------------------------------

export function useCatalogs() {
  return useQuery({
    queryKey: cosmicQueryKeys.catalogs(),
    queryFn: async () => {
      const { data } = await apiClient.get<CatalogsResponse>(`${BASE}/catalogs`);
      return data;
    },
  });
}

export function useQueryCatalog(params: QueryParams, enabled = false) {
  return useQuery({
    queryKey: cosmicQueryKeys.query(params),
    queryFn: async () => {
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
    },
    enabled,
  });
}

export function useCrossmatch(params: CrossmatchParams, enabled = false) {
  return useQuery({
    queryKey: cosmicQueryKeys.crossmatch(params),
    queryFn: async () => {
      const { data } = await apiClient.get<QueryResponse>(`${BASE}/crossmatch`, {
        params,
      });
      return data;
    },
    enabled,
  });
}

export function useResolveObject(name: string, enabled = false) {
  return useQuery({
    queryKey: cosmicQueryKeys.resolve(name),
    queryFn: async () => {
      const { data } = await apiClient.get<ObjectResolveResponse>(
        `${BASE}/resolve/${encodeURIComponent(name)}`,
      );
      return data;
    },
    enabled,
  });
}

export function useLLMStatus() {
  return useQuery({
    queryKey: cosmicQueryKeys.llmStatus(),
    queryFn: async () => {
      const { data } = await apiClient.get<LLMStatusResponse>(`${BASE}/llm/status`);
      return data;
    },
  });
}

export function useHistory() {
  return useQuery({
    queryKey: cosmicQueryKeys.history(),
    queryFn: async () => {
      const { data } = await apiClient.get<QueryHistoryEntry[]>(`${BASE}/history`);
      return data;
    },
  });
}

export function useSavedQueries() {
  return useQuery({
    queryKey: cosmicQueryKeys.savedQueries(),
    queryFn: async () => {
      const { data } = await apiClient.get<SavedQueryEntry[]>(`${BASE}/saved-queries`);
      return data;
    },
  });
}

// -- Mutation hooks ----------------------------------------------------------

export function useInterpretQuery() {
  return useMutation({
    mutationFn: async (req: InterpretQueryRequest) => {
      const { data } = await apiClient.post<InterpretQueryResponse>(
        `${BASE}/query/interpret`,
        req,
      );
      return data;
    },
  });
}

export function useDetectAnomalies() {
  return useMutation({
    mutationFn: async (req: AnomalyRequest) => {
      const { data } = await apiClient.post<AnomalyResponse>(`${BASE}/anomalies`, req);
      return data;
    },
    meta: { handlesError: true },
  });
}

export function useInterpretAnomaly() {
  return useMutation({
    mutationFn: async (anomaly: Record<string, unknown>) => {
      const { data } = await apiClient.post<InterpretAnomalyResponse>(
        `${BASE}/anomalies/interpret`,
        { anomaly },
      );
      return data;
    },
    meta: { handlesError: true },
  });
}

export function useToggleFavorite() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (entryId: string) => {
      const { data } = await apiClient.post<{ is_favorite: boolean }>(
        `${BASE}/history/${entryId}/favorite`,
      );
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: cosmicQueryKeys.history() });
    },
  });
}

export function useSaveQuery() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: SavedQueryCreate) => {
      const { data } = await apiClient.post<SavedQueryEntry>(
        `${BASE}/saved-queries`,
        body,
      );
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: cosmicQueryKeys.savedQueries() });
    },
  });
}

export function useDeleteHistoryEntry() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (entryId: string) => {
      await apiClient.delete(`${BASE}/history/${entryId}`);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: cosmicQueryKeys.history() });
    },
  });
}

export function useRenameHistoryEntry() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, display_label }: { id: string; display_label: string }) => {
      const { data } = await apiClient.patch<QueryHistoryEntry>(
        `${BASE}/history/${id}`,
        { display_label },
      );
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: cosmicQueryKeys.history() });
    },
  });
}

export function useSED() {
  return useMutation({
    mutationFn: async (req: SEDRequest) => {
      const { data } = await apiClient.post<SEDResponse>(`${BASE}/sed`, req);
      return data;
    },
  });
}

export function useDeleteSavedQuery() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (queryId: string) => {
      await apiClient.delete(`${BASE}/saved-queries/${queryId}`);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: cosmicQueryKeys.savedQueries() });
    },
  });
}
