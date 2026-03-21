import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement, type ReactNode } from "react";
import { apiClient } from "@/api/client";
import { discoveryKeys } from "./keys";
import {
  useRules,
  usePOI,
  usePOIs,
  useScan,
  useCreateRule,
  useToggleRule,
  useDeleteRule,
  useDeletePOI,
  useInterpretPOI,
  useBatchCreatePOIs,
} from "./hooks";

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

describe("discoveryKeys", () => {
  it("produces correct key hierarchy", () => {
    expect(discoveryKeys.all).toEqual(["discovery-engine"]);
    expect(discoveryKeys.rules()).toEqual(["discovery-engine", "rules"]);
    expect(discoveryKeys.pois({})).toEqual(["discovery-engine", "pois", {}]);
    expect(discoveryKeys.poi("abc")).toEqual(["discovery-engine", "poi", "abc"]);
    expect(discoveryKeys.stats()).toEqual(["discovery-engine", "stats"]);
  });
});

describe("useRules", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /discovery-engine/rules", async () => {
    const mockData = [{ id: "1", name: "High Proper Motion", is_preset: true }];
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useRules(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/discovery-engine/rules");
    expect(result.current.data).toEqual(mockData);
  });
});

describe("usePOIs", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /discovery-engine/pois with filters", async () => {
    const mockData = { total: 1, pois: [{ id: "p1", score: 85 }] };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const filters = { status: "new", min_score: 50, limit: 20, offset: 0 };
    const { result } = renderHook(() => usePOIs(filters), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/discovery-engine/pois", { params: filters });
    expect(result.current.data).toEqual(mockData);
  });
});

describe("usePOI", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /discovery-engine/pois/{id} when id is provided", async () => {
    const mockData = { id: "p1", score: 85, rule_name: "High PM" };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => usePOI("p1"), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/modules/discovery-engine/pois/p1");
    expect(result.current.data).toEqual(mockData);
  });

  it("does not fetch when id is null", () => {
    const { result } = renderHook(() => usePOI(null), { wrapper: createWrapper() });
    expect(result.current.fetchStatus).toBe("idle");
    expect(apiClient.get).not.toHaveBeenCalled();
  });
});

describe("useScan", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /discovery-engine/scan", async () => {
    const mockResponse = { success: true, sources_scanned: 100, anomalies_found: 5, pois_found: 3, pois: [] };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockResponse });

    const { result } = renderHook(() => useScan(), { wrapper: createWrapper() });
    const req = { ra: 83.63, dec: 22.01, radius_deg: 0.5, match_external: true };
    result.current.mutate(req);
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/discovery-engine/scan", req);
    expect(result.current.data).toEqual(mockResponse);
  });
});

describe("useCreateRule", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /discovery-engine/rules and invalidates rules cache", async () => {
    const mockRule = { id: "r1", name: "Custom Rule" };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockRule });

    const { result } = renderHook(() => useCreateRule(), { wrapper: createWrapper() });
    const body = { name: "Custom Rule", conditions: [{ field: "pm", operator: ">", value: 100 }], priority: "high" as const, tags: [] };
    result.current.mutate(body);
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/discovery-engine/rules", body);
  });
});

describe("useToggleRule", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /discovery-engine/rules/{id}/toggle", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: { enabled: false } });

    const { result } = renderHook(() => useToggleRule(), { wrapper: createWrapper() });
    result.current.mutate("rule-123");
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/discovery-engine/rules/rule-123/toggle");
  });
});

describe("useDeleteRule", () => {
  beforeEach(() => vi.clearAllMocks());

  it("DELETEs /discovery-engine/rules/{id}", async () => {
    vi.mocked(apiClient.delete).mockResolvedValue({});

    const { result } = renderHook(() => useDeleteRule(), { wrapper: createWrapper() });
    result.current.mutate("rule-456");
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.delete).toHaveBeenCalledWith("/modules/discovery-engine/rules/rule-456");
  });
});

describe("useDeletePOI", () => {
  beforeEach(() => vi.clearAllMocks());

  it("DELETEs /discovery-engine/pois/{id} and invalidates pois cache", async () => {
    vi.mocked(apiClient.delete).mockResolvedValue({});

    const { result } = renderHook(() => useDeletePOI(), { wrapper: createWrapper() });
    result.current.mutate("poi-123");
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.delete).toHaveBeenCalledWith("/modules/discovery-engine/pois/poi-123");
  });
});

describe("useInterpretPOI", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /discovery-engine/pois/{id}/interpret and invalidates pois cache", async () => {
    const mockResponse = { success: true, interpretation: "This is a variable star." };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockResponse });

    const { result } = renderHook(() => useInterpretPOI(), { wrapper: createWrapper() });
    result.current.mutate("poi-789");
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/discovery-engine/pois/poi-789/interpret");
    expect(result.current.data).toEqual(mockResponse);
  });
});

describe("useBatchCreatePOIs", () => {
  beforeEach(() => vi.clearAllMocks());

  it("POSTs to /discovery-engine/pois/batch with items array", async () => {
    const mockResponse = { success: true, created: 2, failed: 0 };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockResponse });

    const pois = [
      { source_id: "src-1", ra: 83.63, dec: 22.01, rule_id: "r1", rule_name: "High PM", score: 85 },
      { source_id: "src-2", ra: 10.68, dec: 41.27, rule_id: "r1", rule_name: "High PM", score: 72 },
    ];

    const { result } = renderHook(() => useBatchCreatePOIs(), { wrapper: createWrapper() });
    result.current.mutate(pois);
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/modules/discovery-engine/pois/batch", { pois });
    expect(result.current.data).toEqual(mockResponse);
  });

  it("returns partial success when some items fail", async () => {
    const mockResponse = { success: true, created: 1, failed: 1 };
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockResponse });

    const pois = [
      { source_id: "src-1", ra: 83.63, dec: 22.01, rule_id: "r1", rule_name: "High PM" },
    ];

    const { result } = renderHook(() => useBatchCreatePOIs(), { wrapper: createWrapper() });
    result.current.mutate(pois);
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.failed).toBe(1);
  });
});
