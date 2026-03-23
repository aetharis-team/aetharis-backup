import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement, type ReactNode } from "react";
import { apiClient } from "@/api/client";
import { adminKeys } from "./keys";
import {
  useUsers,
  usePipelineStatus,
  usePipelineHistory,
  useTriggerPipeline,
  useSourceHealth,
  useCacheStats,
  useUserUsage,
  useGdprPendingDeletions,
  usePurgeUser,
  useClearCache,
} from "./hooks";

vi.mock("@/api/client", () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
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

describe("adminKeys", () => {
  it("produces correct key hierarchy", () => {
    expect(adminKeys.all).toEqual(["admin"]);
    expect(adminKeys.pipelineStatus()).toEqual(["admin", "pipeline-status"]);
    expect(adminKeys.sourceHealth()).toEqual(["admin", "source-health"]);
    expect(adminKeys.cacheStats()).toEqual(["admin", "cache-stats"]);
  });
});

describe("useUsers", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /admin/users", async () => {
    const mockData = { users: [], total: 0 };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useUsers(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/admin/users", { params: undefined });
    expect(result.current.data).toEqual(mockData);
  });

  it("passes role filter as param", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: { users: [], total: 0 } });

    const { result } = renderHook(() => useUsers({ role: "admin" }), {
      wrapper: createWrapper(),
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/admin/users", { params: { role: "admin" } });
  });
});

describe("useUserUsage", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /admin/usage/:id", async () => {
    const mockData = { modules: { cosmic_queries: { daily: 5, monthly: 50 } } };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useUserUsage("user-123"), {
      wrapper: createWrapper(),
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/admin/usage/user-123");
  });
});

describe("usePipelineStatus", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /admin/pipeline/status", async () => {
    const mockData = [{ job_id: "refresh_tle", name: "TLE", next_run_time: null }];
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => usePipelineStatus(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/admin/pipeline/status");
  });
});

describe("usePipelineHistory", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /admin/pipeline/history with params", async () => {
    const mockData = { runs: [], total: 0 };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(
      () => usePipelineHistory({ source: "tle", limit: 10 }),
      { wrapper: createWrapper() },
    );
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/admin/pipeline/history", {
      params: { source: "tle", limit: 10 },
    });
  });
});

describe("useTriggerPipeline", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /admin/pipeline/trigger/:jobId", async () => {
    const mockRun = { id: "1", source: "tle", status: "success" };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockRun });

    const { result } = renderHook(() => useTriggerPipeline(), { wrapper: createWrapper() });
    result.current.mutate("refresh_tle");
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/admin/pipeline/trigger/refresh_tle");
  });
});

describe("useSourceHealth", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /admin/health/sources", async () => {
    const mockData = [{ source: "spacetrack", healthy: true, latency_ms: 42 }];
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useSourceHealth(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/admin/health/sources");
  });
});

describe("useCacheStats", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /admin/cache/stats", async () => {
    const mockData = { hits: 100, misses: 20, sets: 50, key_count: 30 };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useCacheStats(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/admin/cache/stats");
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useGdprPendingDeletions", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /admin/gdpr/pending-deletions", async () => {
    const mockData = {
      users: [
        {
          id: "user-1",
          email: "user@example.com",
          role: "user",
          is_active: false,
          created_at: "2025-01-01T00:00:00Z",
          consented_at: "2025-01-02T00:00:00Z",
          newsletter_opt_in: false,
          deletion_requested_at: "2026-01-01T00:00:00Z",
        },
      ],
    };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useGdprPendingDeletions(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/admin/gdpr/pending-deletions");
    expect(result.current.data).toEqual(mockData);
  });

  it("returns empty users array when no pending deletions", async () => {
    const mockData = { users: [] };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useGdprPendingDeletions(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual({ users: [] });
  });
});

describe("usePurgeUser", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /admin/gdpr/purge/:userId", async () => {
    const mockResponse = { message: "User user-1 purged" };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockResponse });

    const { result } = renderHook(() => usePurgeUser(), { wrapper: createWrapper() });
    result.current.mutate("user-1");
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/admin/gdpr/purge/user-1");
    expect(result.current.data).toEqual(mockResponse);
  });

  it("produces correct gdprPendingDeletions query key", () => {
    expect(adminKeys.gdprPendingDeletions()).toEqual(["admin", "gdpr-pending-deletions"]);
  });
});

describe("useClearCache", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /admin/cache/clear/:source", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: undefined });

    const { result } = renderHook(() => useClearCache(), { wrapper: createWrapper() });
    result.current.mutate("celestrak");
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/admin/cache/clear/celestrak");
  });
});
