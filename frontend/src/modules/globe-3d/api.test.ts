import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement, type ReactNode } from "react";
import { apiClient } from "@/api/client";
import { globe3dKeys } from "./keys";
import {
  useViews,
  useView,
  useTracked,
  useOrbitalInfo,
  useGroundTrack,
  useGenerateCZML,
  useTrackedCZML,
  useTrackObject,
  useUntrackObject,
  useCheckVisibility,
} from "./hooks";

vi.mock("@/api/client", () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
  },
}));

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return createElement(QueryClientProvider, { client: queryClient }, children);
  };
}

describe("globe3dKeys", () => {
  it("produces correct key hierarchy", () => {
    expect(globe3dKeys.all).toEqual(["globe-3d"]);
    expect(globe3dKeys.views()).toEqual(["globe-3d", "views"]);
    expect(globe3dKeys.tracked()).toEqual(["globe-3d", "tracked"]);
    expect(globe3dKeys.orbitalInfo(25544)).toEqual([
      "globe-3d",
      "orbital-info",
      25544,
    ]);
    expect(globe3dKeys.groundTrack(25544, 90, 60)).toEqual([
      "globe-3d",
      "ground-track",
      25544,
      90,
      60,
    ]);
    expect(globe3dKeys.view("v1")).toEqual(["globe-3d", "view", "v1"]);
  });
});

describe("useViews", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /globe-3d/views", async () => {
    const mockData = [{ id: "v1", name: "Default", is_default: true }];
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useViews(), {
      wrapper: createWrapper(),
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/globe-3d/views");
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useTracked", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /globe-3d/tracked", async () => {
    const mockData = [{ id: "t1", norad_id: 25544, is_favorite: true }];
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useTracked(), {
      wrapper: createWrapper(),
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/globe-3d/tracked");
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useOrbitalInfo", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /globe-3d/orbital-info/{noradId}", async () => {
    const mockData = {
      norad_id: 25544,
      inclination_deg: 51.6,
      eccentricity: 0.0001,
      period_minutes: 92.9,
      altitude_km_approx: 408,
      orbit_type: "LEO",
      raan_deg: 120.5,
      arg_perigee_deg: 45.2,
      mean_motion_rev_day: 15.49,
      error: null,
    };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useOrbitalInfo(25544), {
      wrapper: createWrapper(),
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/globe-3d/orbital-info/25544");
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useGroundTrack", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /globe-3d/ground-track/{noradId} with query params", async () => {
    const mockData = {
      norad_id: 25544,
      points: [
        { lat: 51.6, lon: -0.1, alt_km: 408.0, time: "2026-03-21T00:00:00Z" },
        { lat: 51.7, lon: 0.5, alt_km: 408.1, time: "2026-03-21T00:01:00Z" },
      ],
      duration_minutes: 90,
    };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(
      () => useGroundTrack(25544, 90, 60),
      { wrapper: createWrapper() },
    );
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith(
      "/modules/globe-3d/ground-track/25544",
      { params: { duration_minutes: 90, step_seconds: 60 } },
    );
    expect(result.current.data).toEqual(mockData);
  });

  it("does not fetch when disabled", async () => {
    renderHook(
      () => useGroundTrack(25544, 90, 60, false),
      { wrapper: createWrapper() },
    );
    // Give it a tick to ensure it doesn't fire
    await new Promise((r) => setTimeout(r, 50));
    expect(apiClient.get).not.toHaveBeenCalled();
  });
});

describe("useGenerateCZML", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /globe-3d/czml", async () => {
    const mockResponse = { czml: [{ id: "document" }], object_count: 1 };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockResponse });

    const { result } = renderHook(() => useGenerateCZML(), {
      wrapper: createWrapper(),
    });
    const req = { category: "stations" };
    result.current.mutate(req);
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/globe-3d/czml", req);
    expect(result.current.data).toEqual(mockResponse);
  });
});

describe("useTrackedCZML", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /globe-3d/tracked/czml", async () => {
    const mockResponse = { czml: [{ id: "document" }], object_count: 3 };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockResponse });

    const { result } = renderHook(() => useTrackedCZML(), {
      wrapper: createWrapper(),
    });
    result.current.mutate();
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/globe-3d/tracked/czml");
    expect(result.current.data).toEqual(mockResponse);
  });
});

describe("useTrackObject", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /globe-3d/tracked", async () => {
    const mockResponse = {
      id: "t1",
      norad_id: 25544,
      custom_label: "ISS",
      is_favorite: false,
      created_at: "2026-01-01T00:00:00Z",
    };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockResponse });

    const { result } = renderHook(() => useTrackObject(), {
      wrapper: createWrapper(),
    });
    const req = { norad_id: 25544, custom_label: "ISS" };
    result.current.mutate(req);
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/globe-3d/tracked", req);
    expect(result.current.data).toEqual(mockResponse);
  });
});

describe("useUntrackObject", () => {
  beforeEach(() => vi.clearAllMocks());

  it("DELETEs /globe-3d/tracked/{id}", async () => {
    vi.mocked(apiClient.delete).mockResolvedValue({ data: null });

    const { result } = renderHook(() => useUntrackObject(), {
      wrapper: createWrapper(),
    });
    result.current.mutate("t1");
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.delete).toHaveBeenCalledWith("/modules/globe-3d/tracked/t1");
  });
});

describe("useView", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /globe-3d/views/{viewId}", async () => {
    const mockData = { id: "v1", name: "Default", is_default: true };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useView("v1"), {
      wrapper: createWrapper(),
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/globe-3d/views/v1");
    expect(result.current.data).toEqual(mockData);
  });

  it("does not fetch when viewId is null", async () => {
    const { result } = renderHook(() => useView(null), {
      wrapper: createWrapper(),
    });
    await new Promise((r) => setTimeout(r, 50));
    expect(result.current.fetchStatus).toBe("idle");
    expect(apiClient.get).not.toHaveBeenCalled();
  });
});

describe("useCheckVisibility", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /globe-3d/visibility with norad_id as query param", async () => {
    const mockResponse = {
      norad_id: 25544,
      altitude_deg: 45.2,
      azimuth_deg: 120.3,
      distance_km: 800.5,
      is_visible: true,
    };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockResponse });

    const { result } = renderHook(() => useCheckVisibility(), {
      wrapper: createWrapper(),
    });
    result.current.mutate({
      noradId: 25544,
      observer_lat: 48.8566,
      observer_lon: 2.3522,
      observer_alt: 0,
      source: "celestrak",
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith(
      "/modules/globe-3d/visibility",
      { observer_lat: 48.8566, observer_lon: 2.3522, observer_alt: 0, source: "celestrak" },
      { params: { norad_id: 25544 } },
    );
    expect(result.current.data).toEqual(mockResponse);
  });
});
