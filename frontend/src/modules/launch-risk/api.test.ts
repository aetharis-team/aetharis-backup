import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement, type ReactNode } from "react";
import { apiClient } from "@/api/client";
import { launchRiskKeys } from "./keys";
import {
  useSites,
  useOrbits,
  useDataSources,
  useAssessRisk,
} from "./hooks";

vi.mock("@/api/client", () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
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

describe("launchRiskKeys", () => {
  it("produces correct key hierarchy", () => {
    expect(launchRiskKeys.all).toEqual(["launch-risk"]);
    expect(launchRiskKeys.sites()).toEqual(["launch-risk", "sites"]);
    expect(launchRiskKeys.orbits()).toEqual(["launch-risk", "orbits"]);
    expect(launchRiskKeys.dataSources()).toEqual(["launch-risk", "data-sources"]);
  });
});

describe("useSites", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /launch-risk/sites", async () => {
    const mockData = { sites: [{ name: "Kourou (CSG)", lat: 5.236, lon: -52.775, country: "French Guiana", operator: "ESA/Arianespace", description: "Spaceport" }], count: 1 };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useSites(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/sites");
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useOrbits", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /launch-risk/orbits", async () => {
    const mockData = { orbits: [{ name: "LEO (400km)", alt_min: 350, alt_max: 450, typical_inc: 51.6, description: "Low Earth Orbit", use_cases: ["ISS"] }], count: 1 };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useOrbits(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/orbits");
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useDataSources", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /launch-risk/data-sources/status", async () => {
    const mockData = { celestrak: { available: true }, spacetrack: { available: false } };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useDataSources(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/data-sources/status");
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useAssessRisk", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /launch-risk/assess", async () => {
    const mockResponse = { overall_score: 42.5, risk_level: "Medium", success_probability: 0.85, collision_probability: 0.0003, conjunction_events: 2, risk_factors: { debris_density: 8, collision_probability: 12, conjunction_events: 6, orbital_congestion: 5, temporal: 3, total: 34 }, high_risk_objects: [], recommendations: ["Proceed with caution"], optimal_windows: [], density_analysis: { total_objects: 500, debris_count: 200, satellite_count: 250, rocket_body_count: 50, altitude_band: "350-450 km", shell_volume_km3: 1e9, density_per_1000km3: 0.5, risk_level: "moderate" } };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockResponse });

    const { result } = renderHook(() => useAssessRisk(), { wrapper: createWrapper() });
    const req = { launch_site: "Kourou (CSG)", target_orbit: "LEO (400km)", source: "celestrak" as const };
    result.current.mutate(req);
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/launch-risk/assess", req);
    expect(result.current.data).toEqual(mockResponse);
  });
});
