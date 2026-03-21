import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement, type ReactNode } from "react";
import { apiClient } from "@/api/client";
import { useTLECategories, useTLEData } from "./api-tle";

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

describe("useTLECategories", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /launch-risk/tle/categories", async () => {
    const mockData = { categories: { stations: "Space Stations", weather: "Weather" } };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useTLECategories(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/tle/categories");
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useTLEData", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /launch-risk/tle/{category} without limit", async () => {
    const mockData = { category: "stations", count: 2, satellites: [{ name: "ISS" }] };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useTLEData("stations"), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/tle/stations", { params: {} });
    expect(result.current.data).toEqual(mockData);
  });

  it("passes limit param when provided", async () => {
    const mockData = { category: "weather", count: 1, satellites: [{ name: "NOAA 19" }] };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useTLEData("weather", 10), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/tle/weather", {
      params: { limit: 10 },
    });
    expect(result.current.data).toEqual(mockData);
  });

  it("does not fetch when category is null", () => {
    const { result } = renderHook(() => useTLEData(null), { wrapper: createWrapper() });
    expect(result.current.fetchStatus).toBe("idle");
    expect(apiClient.get).not.toHaveBeenCalled();
  });
});
