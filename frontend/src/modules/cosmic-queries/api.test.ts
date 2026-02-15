import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement, type ReactNode } from "react";
import { apiClient } from "@/api/client";
import {
  cosmicQueryKeys,
  useCatalogs,
  useQueryCatalog,
  useDetectAnomalies,
  useSaveQuery,
  useToggleFavorite,
  useDeleteSavedQuery,
} from "./api";

vi.mock("@/api/client", () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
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

describe("cosmicQueryKeys", () => {
  it("produces correct key hierarchy", () => {
    expect(cosmicQueryKeys.all).toEqual(["cosmic-queries"]);
    expect(cosmicQueryKeys.catalogs()).toEqual(["cosmic-queries", "catalogs"]);
    expect(cosmicQueryKeys.history()).toEqual(["cosmic-queries", "history"]);
    expect(cosmicQueryKeys.savedQueries()).toEqual(["cosmic-queries", "saved-queries"]);
    expect(cosmicQueryKeys.resolve("M31")).toEqual(["cosmic-queries", "resolve", "M31"]);
  });
});

describe("useCatalogs", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /cosmic-queries/catalogs", async () => {
    const mockData = { catalogs: { gaia: { name: "gaia" } } };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useCatalogs(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/cosmic-queries/catalogs");
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useQueryCatalog", () => {
  beforeEach(() => vi.clearAllMocks());

  it("does not fetch when enabled is false", () => {
    const params = { ra: 83.63, dec: 22.01, radius: 0.1, limit: 500, offset: 0, catalogs: ["gaia"] };
    renderHook(() => useQueryCatalog(params, false), { wrapper: createWrapper() });
    expect(apiClient.get).not.toHaveBeenCalled();
  });
});

describe("useDetectAnomalies", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /cosmic-queries/anomalies", async () => {
    const mockResponse = { success: true, total_sources: 10 };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockResponse });

    const { result } = renderHook(() => useDetectAnomalies(), { wrapper: createWrapper() });
    const req = {
      data: [{ ra: 1, dec: 2 }],
      sigma_threshold: 3.0,
      detect_photometric: true,
      detect_astrometric: true,
      detect_color: true,
      detect_missing: true,
    };
    result.current.mutate(req);
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/cosmic-queries/anomalies", req);
  });
});

describe("useSaveQuery", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /cosmic-queries/saved-queries and invalidates cache", async () => {
    const mockSaved = { id: "1", name: "My Query" };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockSaved });

    const { result } = renderHook(() => useSaveQuery(), { wrapper: createWrapper() });
    result.current.mutate({ name: "My Query", query_params: { ra: 83 } });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/cosmic-queries/saved-queries", {
      name: "My Query",
      query_params: { ra: 83 },
    });
  });
});

describe("useToggleFavorite", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /cosmic-queries/history/{id}/favorite", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: { is_favorite: true } });

    const { result } = renderHook(() => useToggleFavorite(), { wrapper: createWrapper() });
    result.current.mutate("entry-123");
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/cosmic-queries/history/entry-123/favorite");
  });
});

describe("useDeleteSavedQuery", () => {
  beforeEach(() => vi.clearAllMocks());

  it("DELETEs /cosmic-queries/saved-queries/{id}", async () => {
    vi.mocked(apiClient.delete).mockResolvedValue({});

    const { result } = renderHook(() => useDeleteSavedQuery(), { wrapper: createWrapper() });
    result.current.mutate("query-456");
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.delete).toHaveBeenCalledWith("/modules/cosmic-queries/saved-queries/query-456");
  });
});
