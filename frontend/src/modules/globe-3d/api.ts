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
  VisibilityParams,
  VisibilityResponse,
} from "@/api/types";

const BASE = "/modules/globe-3d";

export async function fetchViews(): Promise<SavedViewResponse[]> {
  const { data } = await apiClient.get<SavedViewResponse[]>(`${BASE}/views`);
  return data;
}

export async function fetchTracked(): Promise<TrackedObjectResponse[]> {
  const { data } = await apiClient.get<TrackedObjectResponse[]>(
    `${BASE}/tracked`,
  );
  return data;
}

export async function fetchOrbitalInfo(
  noradId: number,
): Promise<OrbitalInfoResponse> {
  const { data } = await apiClient.get<OrbitalInfoResponse>(
    `${BASE}/orbital-info/${noradId}`,
  );
  return data;
}

export async function fetchGroundTrack(
  noradId: number,
  durationMinutes: number,
  stepSeconds: number,
): Promise<GroundTrackResponse> {
  const { data } = await apiClient.get<GroundTrackResponse>(
    `${BASE}/ground-track/${noradId}`,
    { params: { duration_minutes: durationMinutes, step_seconds: stepSeconds } },
  );
  return data;
}

export async function generateCZML(
  req: Partial<CZMLGenerateRequest>,
): Promise<CZMLResponse> {
  const { data } = await apiClient.post<CZMLResponse>(`${BASE}/czml`, req);
  return data;
}

export async function generateTrackedCZML(): Promise<CZMLResponse> {
  const { data } = await apiClient.post<CZMLResponse>(
    `${BASE}/tracked/czml`,
  );
  return data;
}

export async function trackObject(
  req: TrackedObjectCreate,
): Promise<TrackedObjectResponse> {
  const { data } = await apiClient.post<TrackedObjectResponse>(
    `${BASE}/tracked`,
    req,
  );
  return data;
}

export async function updateTracked(
  id: string,
  body: TrackedObjectUpdate,
): Promise<TrackedObjectResponse> {
  const { data } = await apiClient.patch<TrackedObjectResponse>(
    `${BASE}/tracked/${id}`,
    body,
  );
  return data;
}

export async function untrackObject(id: string): Promise<void> {
  await apiClient.delete(`${BASE}/tracked/${id}`);
}

export async function createView(
  req: SavedViewCreate,
): Promise<SavedViewResponse> {
  const { data } = await apiClient.post<SavedViewResponse>(
    `${BASE}/views`,
    req,
  );
  return data;
}

export async function updateView(
  id: string,
  body: SavedViewUpdate,
): Promise<SavedViewResponse> {
  const { data } = await apiClient.patch<SavedViewResponse>(
    `${BASE}/views/${id}`,
    body,
  );
  return data;
}

export async function deleteView(id: string): Promise<void> {
  await apiClient.delete(`${BASE}/views/${id}`);
}

export async function fetchView(viewId: string): Promise<SavedViewResponse> {
  const { data } = await apiClient.get<SavedViewResponse>(
    `${BASE}/views/${viewId}`,
  );
  return data;
}

export async function checkVisibility(
  noradId: number,
  body: VisibilityParams,
): Promise<VisibilityResponse> {
  const { data } = await apiClient.post<VisibilityResponse>(
    `${BASE}/visibility`,
    body,
    { params: { norad_id: noradId } },
  );
  return data;
}
