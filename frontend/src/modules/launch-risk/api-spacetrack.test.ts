import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement, type ReactNode } from "react";
import { apiClient } from "@/api/client";
import { useSpaceTrackObjects, useSpaceTrackStatus } from "./api-spacetrack";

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

describe("useSpaceTrackObjects", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /launch-risk/spacetrack/objects without params", async () => {
    const mockData = { count: 0, objects: [] };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useSpaceTrackObjects(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/spacetrack/objects", { params: {} });
    expect(result.current.data).toEqual(mockData);
  });

  it("passes limit param when provided", async () => {
    const mockData = { count: 5, objects: [{ id: 1 }] };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useSpaceTrackObjects(50), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/spacetrack/objects", {
      params: { limit: 50 },
    });
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useSpaceTrackStatus", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /launch-risk/spacetrack/status", async () => {
    const mockData = { available: true };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useSpaceTrackStatus(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/launch-risk/spacetrack/status");
    expect(result.current.data).toEqual(mockData);
  });
});
