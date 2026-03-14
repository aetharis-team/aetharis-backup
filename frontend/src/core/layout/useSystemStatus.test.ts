import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement, type ReactNode } from "react";
import { apiClient } from "@/api/client";
import { useSystemStatus, deriveOverallHealth } from "./useSystemStatus";
import type { SystemStatus } from "./useSystemStatus";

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

const baseStatus: SystemStatus = {
  api: true,
  database: true,
  redis: true,
  llm: { available: true, model: "test-model" },
  sources: [{ name: "spacetrack", healthy: true }],
};

describe("useSystemStatus", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /status/summary", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: baseStatus });

    const { result } = renderHook(() => useSystemStatus(), { wrapper: createWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/status/summary");
    expect(result.current.data).toEqual(baseStatus);
  });
});

describe("deriveOverallHealth", () => {
  it("returns ok when all healthy", () => {
    expect(deriveOverallHealth(baseStatus)).toBe("ok");
  });

  it("returns error when database down", () => {
    expect(deriveOverallHealth({ ...baseStatus, database: false })).toBe("error");
  });

  it("returns error when redis down", () => {
    expect(deriveOverallHealth({ ...baseStatus, redis: false })).toBe("error");
  });

  it("returns degraded when llm unavailable", () => {
    expect(
      deriveOverallHealth({ ...baseStatus, llm: { available: false, model: null } }),
    ).toBe("degraded");
  });

  it("returns degraded when a source is unhealthy", () => {
    expect(
      deriveOverallHealth({
        ...baseStatus,
        sources: [{ name: "spacetrack", healthy: false }],
      }),
    ).toBe("degraded");
  });

  it("returns ok with no sources", () => {
    expect(deriveOverallHealth({ ...baseStatus, sources: [] })).toBe("ok");
  });
});
