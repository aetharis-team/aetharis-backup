import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/api/client";
import type {
  RuleCreate,
  RuleUpdate,
  ScanRequest,
  StatusUpdateRequest,
  BatchPOIItem,
  RuleResponse,
  POIResponse,
  POIListResponse,
  ScanResponse,
  StatsResponse,
  InterpretResponse,
  BatchCreateResponse,
} from "@/api/types";

// -- Query key factory -------------------------------------------------------

export const discoveryKeys = {
  all: ["discovery-engine"] as const,
  rules: () => [...discoveryKeys.all, "rules"] as const,
  pois: (filters?: object) => [...discoveryKeys.all, "pois", filters] as const,
  poi: (id: string) => [...discoveryKeys.all, "poi", id] as const,
  stats: () => [...discoveryKeys.all, "stats"] as const,
};

const BASE = "/modules/discovery-engine";

// -- Query hooks -------------------------------------------------------------

export function useRules() {
  return useQuery({
    queryKey: discoveryKeys.rules(),
    queryFn: async () => {
      const { data } = await apiClient.get<RuleResponse[]>(`${BASE}/rules`);
      return data;
    },
  });
}

export function usePOIs(filters?: Record<string, unknown>) {
  return useQuery({
    queryKey: discoveryKeys.pois(filters),
    queryFn: async () => {
      const { data } = await apiClient.get<POIListResponse>(`${BASE}/pois`, { params: filters });
      return data;
    },
  });
}

export function usePOI(id: string | null) {
  return useQuery({
    queryKey: discoveryKeys.poi(id ?? ""),
    queryFn: async () => {
      const { data } = await apiClient.get<POIResponse>(`${BASE}/pois/${id}`);
      return data;
    },
    enabled: id !== null,
  });
}

export function useStats() {
  return useQuery({
    queryKey: discoveryKeys.stats(),
    queryFn: async () => {
      const { data } = await apiClient.get<StatsResponse>(`${BASE}/stats`);
      return data;
    },
  });
}

// -- Mutation hooks ----------------------------------------------------------

export function useScan() {
  return useMutation({
    mutationFn: async (req: ScanRequest) => {
      const { data } = await apiClient.post<ScanResponse>(`${BASE}/scan`, req);
      return data;
    },
  });
}

export function useCreateRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: RuleCreate) => {
      const { data } = await apiClient.post<RuleResponse>(`${BASE}/rules`, body);
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.rules() });
    },
  });
}

export function useUpdateRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ ruleId, body }: { ruleId: string; body: RuleUpdate }) => {
      const { data } = await apiClient.put<RuleResponse>(`${BASE}/rules/${ruleId}`, body);
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.rules() });
    },
  });
}

export function useToggleRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (ruleId: string) => {
      const { data } = await apiClient.post<{ enabled: boolean }>(`${BASE}/rules/${ruleId}/toggle`);
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.rules() });
    },
  });
}

export function useDeleteRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (ruleId: string) => {
      await apiClient.delete(`${BASE}/rules/${ruleId}`);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.rules() });
    },
  });
}

export function useDeletePOI() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (poiId: string) => {
      await apiClient.delete(`${BASE}/pois/${poiId}`);
    },
    onSuccess: (_data, poiId) => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.pois() });
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.poi(poiId) });
    },
  });
}

export function useUpdatePOIStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ poiId, body }: { poiId: string; body: StatusUpdateRequest }) => {
      const { data } = await apiClient.post<{ success: boolean }>(`${BASE}/pois/${poiId}/status`, body);
      return data;
    },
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
    mutationFn: async (poiId: string) => {
      const { data } = await apiClient.post<InterpretResponse>(`${BASE}/pois/${poiId}/interpret`);
      return data;
    },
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
    mutationFn: async (pois: BatchPOIItem[]) => {
      const { data } = await apiClient.post<BatchCreateResponse>(
        `${BASE}/pois/batch`,
        { pois },
      );
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.pois() });
      void queryClient.invalidateQueries({ queryKey: discoveryKeys.stats() });
    },
    meta: { handlesError: true },
  });
}

