import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/api/client";
import type {
  CZMLGenerateRequest,
  CZMLResponse,
  OrbitalInfoResponse,
  GroundTrackResponse,
  TrackedObjectCreate,
  TrackedObjectUpdate,
  TrackedObjectResponse,
  SavedViewCreate,
  SavedViewUpdate,
  SavedViewResponse,
} from "@/api/types";

// -- Query key factory -------------------------------------------------------

export const globe3dKeys = {
  all: ["globe-3d"] as const,
  views: () => [...globe3dKeys.all, "views"] as const,
  tracked: () => [...globe3dKeys.all, "tracked"] as const,
  orbitalInfo: (noradId: number) =>
    [...globe3dKeys.all, "orbital-info", noradId] as const,
  groundTrack: (noradId: number, durationMinutes: number, stepSeconds: number) =>
    [...globe3dKeys.all, "ground-track", noradId, durationMinutes, stepSeconds] as const,
};

const BASE = "/modules/globe-3d";

// -- Query hooks -------------------------------------------------------------

export function useViews() {
  return useQuery({
    queryKey: globe3dKeys.views(),
    queryFn: async () => {
      const { data } = await apiClient.get<SavedViewResponse[]>(`${BASE}/views`);
      return data;
    },
  });
}

export function useTracked() {
  return useQuery({
    queryKey: globe3dKeys.tracked(),
    queryFn: async () => {
      const { data } = await apiClient.get<TrackedObjectResponse[]>(
        `${BASE}/tracked`,
      );
      return data;
    },
  });
}

export function useOrbitalInfo(noradId: number, enabled = true) {
  return useQuery({
    queryKey: globe3dKeys.orbitalInfo(noradId),
    queryFn: async () => {
      const { data } = await apiClient.get<OrbitalInfoResponse>(
        `${BASE}/orbital-info/${noradId}`,
      );
      return data;
    },
    enabled,
  });
}

export function useGroundTrack(
  noradId: number,
  durationMinutes = 90,
  stepSeconds = 60,
  enabled = true,
) {
  return useQuery({
    queryKey: globe3dKeys.groundTrack(noradId, durationMinutes, stepSeconds),
    queryFn: async () => {
      const { data } = await apiClient.get<GroundTrackResponse>(
        `${BASE}/ground-track/${noradId}`,
        { params: { duration_minutes: durationMinutes, step_seconds: stepSeconds } },
      );
      return data;
    },
    enabled,
    staleTime: 5 * 60 * 1000,
  });
}

// -- Mutation hooks ----------------------------------------------------------

export function useGenerateCZML() {
  return useMutation({
    mutationFn: async (req: Partial<CZMLGenerateRequest>) => {
      const { data } = await apiClient.post<CZMLResponse>(`${BASE}/czml`, req);
      return data;
    },
  });
}

export function useTrackedCZML() {
  return useMutation({
    mutationFn: async () => {
      const { data } = await apiClient.post<CZMLResponse>(
        `${BASE}/tracked/czml`,
      );
      return data;
    },
  });
}

export function useTrackObject() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (req: TrackedObjectCreate) => {
      const { data } = await apiClient.post<TrackedObjectResponse>(
        `${BASE}/tracked`,
        req,
      );
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.tracked() });
    },
  });
}

export function useUpdateTracked() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      id,
      ...body
    }: TrackedObjectUpdate & { id: string }) => {
      const { data } = await apiClient.put<TrackedObjectResponse>(
        `${BASE}/tracked/${id}`,
        body,
      );
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.tracked() });
    },
  });
}

export function useUntrackObject() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await apiClient.delete(`${BASE}/tracked/${id}`);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.tracked() });
    },
  });
}

export function useCreateView() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (req: SavedViewCreate) => {
      const { data } = await apiClient.post<SavedViewResponse>(
        `${BASE}/views`,
        req,
      );
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.views() });
    },
  });
}

export function useUpdateView() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      id,
      ...body
    }: SavedViewUpdate & { id: string }) => {
      const { data } = await apiClient.put<SavedViewResponse>(
        `${BASE}/views/${id}`,
        body,
      );
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.views() });
    },
  });
}

export function useDeleteView() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await apiClient.delete(`${BASE}/views/${id}`);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.views() });
    },
  });
}
