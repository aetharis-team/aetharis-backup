import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement, type ReactNode } from "react";
import { apiClient } from "@/api/client";
import { useOrbitalData, useSite, useOrbit } from "./api-orbital";

vi.mock("@/api/client", () => ({
  apiClient: {
    get: vi.fn(),
  },
}));

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return createElement(QueryClientProvider, { client: queryClient }, children);
  };
}

describe("useOrbitalData", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /launch-risk/orbital-data without params", async () => {
    const mockData = { success: true, objects: [], filtered_count: 0, by_type: {} };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useOrbitalData(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/orbital-data", { params: {} });
    expect(result.current.data).toEqual(mockData);
  });

  it("passes query params when provided", async () => {
    const mockData = { success: true, objects: [{ id: 1 }], filtered_count: 1, by_type: { satellite: 1 } };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(
      () => useOrbitalData("LEO", 300, 500, 50),
      { wrapper: createWrapper() },
    );
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/orbital-data", {
      params: { orbit_name: "LEO", alt_min: 300, alt_max: 500, limit: 50 },
    });
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useSite", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /launch-risk/sites/{name}", async () => {
    const mockData = { name: "Kourou", lat: 5.236, lon: -52.775, country: "French Guiana", operator: "ESA", description: "Spaceport" };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useSite("Kourou"), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/sites/Kourou");
    expect(result.current.data).toEqual(mockData);
  });

  it("does not fetch when name is null", () => {
    const { result } = renderHook(() => useSite(null), { wrapper: createWrapper() });
    expect(result.current.fetchStatus).toBe("idle");
    expect(apiClient.get).not.toHaveBeenCalled();
  });
});

describe("useOrbit", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /launch-risk/orbits/{name}", async () => {
    const mockData = { name: "LEO", alt_min: 350, alt_max: 450, typical_inc: 51.6, description: "Low Earth Orbit", use_cases: ["ISS"] };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useOrbit("LEO"), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/orbits/LEO");
    expect(result.current.data).toEqual(mockData);
  });

  it("does not fetch when name is null", () => {
    const { result } = renderHook(() => useOrbit(null), { wrapper: createWrapper() });
    expect(result.current.fetchStatus).toBe("idle");
    expect(apiClient.get).not.toHaveBeenCalled();
  });
});
