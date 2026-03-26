import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchCatalogs,
  fetchQueryCatalog,
  fetchCrossmatch,
  fetchResolveObject,
  fetchLLMStatus,
  fetchHistory,
  fetchSavedQueries,
  interpretQuery,
  detectAnomalies,
  interpretAnomaly,
  toggleFavorite,
  saveQuery,
  deleteHistoryEntry,
  renameHistoryEntry,
  createSED,
  deleteSavedQuery,
  fetchExport,
} from "./api";
import type { ExportParams } from "./api";
import { cosmicQueryKeys } from "./keys";
import type {
  AnomalyRequest,
  SavedQueryCreate,
  InterpretQueryRequest,
  SEDRequest,
} from "@/api/types";
import type { QueryParams, CrossmatchParams } from "./types";

export function useCatalogs() {
  return useQuery({
    queryKey: cosmicQueryKeys.catalogs(),
    queryFn: fetchCatalogs,
  });
}

export function useQueryCatalog(params: QueryParams, enabled = false) {
  return useQuery({
    queryKey: cosmicQueryKeys.query(params),
    queryFn: () => fetchQueryCatalog(params),
    enabled,
  });
}

export function useCrossmatch(params: CrossmatchParams, enabled = false) {
  return useQuery({
    queryKey: cosmicQueryKeys.crossmatch(params),
    queryFn: () => fetchCrossmatch(params),
    enabled,
  });
}

export function useResolveObject(name: string, enabled = false) {
  return useQuery({
    queryKey: cosmicQueryKeys.resolve(name),
    queryFn: () => fetchResolveObject(name),
    enabled,
  });
}

export function useLLMStatus() {
  return useQuery({
    queryKey: cosmicQueryKeys.llmStatus(),
    queryFn: fetchLLMStatus,
  });
}

export function useHistory() {
  return useQuery({
    queryKey: cosmicQueryKeys.history(),
    queryFn: fetchHistory,
  });
}

export function useSavedQueries() {
  return useQuery({
    queryKey: cosmicQueryKeys.savedQueries(),
    queryFn: fetchSavedQueries,
  });
}

export function useInterpretQuery() {
  return useMutation({
    mutationFn: (req: InterpretQueryRequest) => interpretQuery(req),
    meta: { handlesError: true },
  });
}

export function useDetectAnomalies() {
  return useMutation({
    mutationFn: (req: AnomalyRequest) => detectAnomalies(req),
    meta: { handlesError: true },
  });
}

export function useInterpretAnomaly() {
  return useMutation({
    mutationFn: (anomaly: Record<string, unknown>) => interpretAnomaly(anomaly),
    meta: { handlesError: true },
  });
}

export function useToggleFavorite() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (entryId: string) => toggleFavorite(entryId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: cosmicQueryKeys.history() });
    },
  });
}

export function useSaveQuery() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: SavedQueryCreate) => saveQuery(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: cosmicQueryKeys.savedQueries() });
    },
  });
}

export function useDeleteHistoryEntry() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (entryId: string) => deleteHistoryEntry(entryId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: cosmicQueryKeys.history() });
    },
  });
}

export function useRenameHistoryEntry() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, display_label }: { id: string; display_label: string }) =>
      renameHistoryEntry(id, display_label),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: cosmicQueryKeys.history() });
    },
  });
}

export function useSED() {
  return useMutation({
    mutationFn: (req: SEDRequest) => createSED(req),
  });
}

export function useDeleteSavedQuery() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (queryId: string) => deleteSavedQuery(queryId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: cosmicQueryKeys.savedQueries() });
    },
  });
}

export function useExportCatalog() {
  return useMutation({
    mutationFn: (params: ExportParams) => fetchExport(params),
  });
}
