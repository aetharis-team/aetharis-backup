import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/api/client";
import { launchRiskKeys } from "./keys";
import type {
  SpaceTrackObjectsResponse,
  SpaceTrackStatusResponse,
} from "./types-spacetrack";

const BASE = "/modules/launch-risk";

// -- Query hooks -------------------------------------------------------------

export function useSpaceTrackObjects(limit?: number) {
  return useQuery({
    queryKey: launchRiskKeys.spaceTrackObjects(limit),
    queryFn: async () => {
      const params: Record<string, number> = {};
      if (limit !== undefined) params.limit = limit;
      const { data } = await apiClient.get<SpaceTrackObjectsResponse>(
        `${BASE}/spacetrack/objects`,
        { params },
      );
      return data;
    },
  });
}

export function useSpaceTrackStatus() {
  return useQuery({
    queryKey: launchRiskKeys.spaceTrackStatus(),
    queryFn: async () => {
      const { data } = await apiClient.get<SpaceTrackStatusResponse>(
        `${BASE}/spacetrack/status`,
      );
      return data;
    },
  });
}
