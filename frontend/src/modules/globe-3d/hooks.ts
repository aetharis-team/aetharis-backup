import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import {
  fetchViews,
  fetchView,
  fetchTracked,
  fetchOrbitalInfo,
  fetchGroundTrack,
  generateCZML,
  generateTrackedCZML,
  trackObject,
  updateTracked,
  untrackObject,
  createView,
  updateView,
  deleteView,
  checkVisibility,
} from "./api";
import { globe3dKeys } from "./keys";
import type {
  CZMLGenerateRequest,
  TrackedObjectCreate,
  TrackedObjectUpdate,
  SavedViewCreate,
  SavedViewUpdate,
  VisibilityParams,
} from "@/api/types";

export function useViews() {
  return useQuery({
    queryKey: globe3dKeys.views(),
    queryFn: fetchViews,
  });
}

export function useTracked() {
  return useQuery({
    queryKey: globe3dKeys.tracked(),
    queryFn: fetchTracked,
  });
}

export function useOrbitalInfo(noradId: number, enabled = true) {
  return useQuery({
    queryKey: globe3dKeys.orbitalInfo(noradId),
    queryFn: () => fetchOrbitalInfo(noradId),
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
    queryFn: () => fetchGroundTrack(noradId, durationMinutes, stepSeconds),
    enabled,
    staleTime: 5 * 60 * 1000,
  });
}

export function useGenerateCZML() {
  return useMutation({
    mutationFn: (req: Partial<CZMLGenerateRequest>) => generateCZML(req),
    meta: { handlesError: true },
  });
}

export function useTrackedCZML() {
  return useMutation({
    mutationFn: () => generateTrackedCZML(),
    meta: { handlesError: true },
  });
}

export function useTrackObject() {
  const queryClient = useQueryClient();
  const { t } = useTranslation("modules");
  return useMutation({
    mutationFn: (req: TrackedObjectCreate) => trackObject(req),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.tracked() });
    },
    onError: () => {
      toast.error(t("globe3d.tracked.trackError"));
    },
    meta: { handlesError: true },
  });
}

export function useUpdateTracked() {
  const queryClient = useQueryClient();
  const { t } = useTranslation("modules");
  return useMutation({
    mutationFn: ({ id, ...body }: TrackedObjectUpdate & { id: string }) =>
      updateTracked(id, body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.tracked() });
    },
    onError: () => {
      toast.error(t("globe3d.tracked.updateError"));
    },
    meta: { handlesError: true },
  });
}

export function useUntrackObject() {
  const queryClient = useQueryClient();
  const { t } = useTranslation("modules");
  return useMutation({
    mutationFn: (id: string) => untrackObject(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.tracked() });
    },
    onError: () => {
      toast.error(t("globe3d.tracked.untrackError"));
    },
    meta: { handlesError: true },
  });
}

export function useCreateView() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (req: SavedViewCreate) => createView(req),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.views() });
    },
  });
}

export function useUpdateView() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: SavedViewUpdate & { id: string }) =>
      updateView(id, body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.views() });
    },
  });
}

export function useDeleteView() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteView(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: globe3dKeys.views() });
    },
  });
}

export function useView(viewId: string | null) {
  return useQuery({
    queryKey: globe3dKeys.view(viewId ?? ""),
    queryFn: () => fetchView(viewId!),
    enabled: viewId !== null,
  });
}

export function useCheckVisibility() {
  return useMutation({
    mutationFn: ({ noradId, ...body }: VisibilityParams & { noradId: number }) =>
      checkVisibility(noradId, body),
  });
}
