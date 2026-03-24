import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchRules,
  fetchPOIs,
  fetchPOI,
  fetchStats,
  createScan,
  createRule,
  updateRule,
  toggleRule,
  deleteRule,
  deletePOI,
  updatePOIStatus,
  interpretPOI,
  batchCreatePOIs,
} from "./api";
import { discoveryKeys } from "./keys";
import type {
  RuleUpdate,
  ScanRequest,
  StatusUpdateRequest,
  RuleCreate,
  BatchPOICreate,
} from "@/api/types";

export function useRules() {
  return useQuery({
    queryKey: discoveryKeys.rules(),
    queryFn: fetchRules,
  });
}

export function usePOIs(filters?: Record<string, unknown>) {
  return useQuery({
    queryKey: discoveryKeys.pois(filters),
    queryFn: () => fetchPOIs(filters),
  });
}

export function usePOI(id: string | null) {
  return useQuery({
    queryKey: discoveryKeys.poi(id ?? ""),
    queryFn: () => fetchPOI(id!),
    enabled: id !== null,
  });
}

export function useStats() {
  return useQuery({
    queryKey: discoveryKeys.stats(),
    queryFn: fetchStats,
  });
}

export function useScan() {
  return useMutation({
    mutationFn: (req: ScanRequest) => createScan(req),
    meta: { handlesError: true },
  });
}

export function useCreateRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: RuleCreate) => createRule(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.rules() });
    },
  });
}

export function useUpdateRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ ruleId, body }: { ruleId: string; body: RuleUpdate }) =>
      updateRule(ruleId, body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.rules() });
    },
  });
}

export function useToggleRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (ruleId: string) => toggleRule(ruleId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.rules() });
    },
    meta: { handlesError: true },
  });
}

export function useDeleteRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (ruleId: string) => deleteRule(ruleId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.rules() });
    },
    meta: { handlesError: true },
  });
}

export function useDeletePOI() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (poiId: string) => deletePOI(poiId),
    onSuccess: (_data, poiId) => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.pois() });
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.poi(poiId) });
    },
    meta: { handlesError: true },
  });
}

export function useUpdatePOIStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ poiId, body }: { poiId: string; body: StatusUpdateRequest }) =>
      updatePOIStatus(poiId, body),
    onSuccess: (_data, { poiId }) => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.pois() });
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.poi(poiId) });
    },
    meta: { handlesError: true },
  });
}

export function useInterpretPOI() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (poiId: string) => interpretPOI(poiId),
    onSuccess: (_data, poiId) => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.pois() });
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.poi(poiId) });
    },
    meta: { handlesError: true },
  });
}

export function useBatchCreatePOIs() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: BatchPOICreate) => batchCreatePOIs(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.pois() });
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.stats() });
    },
    meta: { handlesError: true },
  });
}

