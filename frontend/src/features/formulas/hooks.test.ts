import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { createElement } from "react";
import {
  useModuleFormulas,
  useAllFormulas,
  useFormula,
  useUserOverrides,
  useUpdateOverride,
  useDeleteOverride,
  useFormulaVersions,
  useUpdateFormula,
  useRevertFormula,
  usePreviewFormula,
  formulaKeys,
} from "./hooks";

// Mock the API module
vi.mock("./api", () => ({
  fetchModuleFormulas: vi.fn(),
  fetchAllFormulas: vi.fn(),
  fetchFormula: vi.fn(),
  fetchUserOverrides: vi.fn(),
  updateUserOverride: vi.fn(),
  deleteUserOverride: vi.fn(),
  fetchFormulaVersions: vi.fn(),
  updateFormula: vi.fn(),
  revertFormula: vi.fn(),
  previewFormula: vi.fn(),
}));

import {
  fetchModuleFormulas,
  fetchAllFormulas,
  fetchFormula,
  fetchUserOverrides,
  updateUserOverride,
  deleteUserOverride,
  fetchFormulaVersions,
  updateFormula,
  revertFormula,
  previewFormula,
} from "./api";

const mockFetchModuleFormulas = vi.mocked(fetchModuleFormulas);
const mockFetchAllFormulas = vi.mocked(fetchAllFormulas);
const mockFetchFormula = vi.mocked(fetchFormula);
const mockFetchUserOverrides = vi.mocked(fetchUserOverrides);
const mockUpdateUserOverride = vi.mocked(updateUserOverride);
const mockDeleteUserOverride = vi.mocked(deleteUserOverride);
const mockFetchFormulaVersions = vi.mocked(fetchFormulaVersions);
const mockUpdateFormula = vi.mocked(updateFormula);
const mockRevertFormula = vi.mocked(revertFormula);
const mockPreviewFormula = vi.mocked(previewFormula);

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

describe("formulaKeys", () => {
  it("generates correct key shapes", () => {
    expect(formulaKeys.all).toEqual(["formulas"]);
    expect(formulaKeys.module("launch_risk")).toEqual(["formulas", "module", "launch_risk"]);
    expect(formulaKeys.overrides()).toEqual(["formulas", "overrides"]);
    expect(formulaKeys.admin()).toEqual(["formulas", "admin"]);
    expect(formulaKeys.versions("test.key")).toEqual(["formulas", "admin", "versions", "test.key"]);
    expect(formulaKeys.detail("test.key")).toEqual(["formulas", "detail", "test.key"]);
  });
});

describe("useModuleFormulas", () => {
  beforeEach(() => vi.clearAllMocks());

  it("fetches module formulas and selects the formulas array", async () => {
    mockFetchModuleFormulas.mockResolvedValue({
      formulas: [
        {
          id: "1", key: "test.f1", name: "Formula 1", description: "d",
          expression: "x+1", parameters: {}, latex: "x+1", category: "cat",
          validity_range_min: null, validity_range_max: null, source: "s",
          module: "test", is_system: true, version: 1, created_at: "2026-01-01", updated_at: null,
        },
      ],
      total: 1, offset: 0, limit: 200,
    });

    const { result } = renderHook(() => useModuleFormulas("test"), { wrapper: createWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toHaveLength(1);
    expect(result.current.data![0]!.key).toBe("test.f1");
  });
});

describe("useAllFormulas", () => {
  beforeEach(() => vi.clearAllMocks());

  it("fetches all formulas and selects the formulas array", async () => {
    mockFetchAllFormulas.mockResolvedValue({
      formulas: [
        {
          id: "1", key: "a.f1", name: "F1", description: "d",
          expression: "x", parameters: {}, latex: "x", category: "c",
          validity_range_min: null, validity_range_max: null, source: "s",
          module: "a", is_system: true, version: 1, created_at: "2026-01-01", updated_at: null,
        },
      ],
      total: 1, offset: 0, limit: 200,
    });

    const { result } = renderHook(() => useAllFormulas(), { wrapper: createWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toHaveLength(1);
  });
});

describe("useFormula", () => {
  beforeEach(() => vi.clearAllMocks());

  it("fetches a single formula by key", async () => {
    const formula = {
      id: "1", key: "test.f1", name: "F1", description: "d",
      expression: "x", parameters: {}, latex: "x", category: "c",
      validity_range_min: null, validity_range_max: null, source: "s",
      module: "test", is_system: true, version: 1, created_at: "2026-01-01", updated_at: null,
    };
    mockFetchFormula.mockResolvedValue(formula);

    const { result } = renderHook(() => useFormula("test.f1"), { wrapper: createWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.key).toBe("test.f1");
  });

  it("does not fetch when key is empty", () => {
    const { result } = renderHook(() => useFormula(""), { wrapper: createWrapper() });
    expect(result.current.fetchStatus).toBe("idle");
  });
});

describe("useUserOverrides", () => {
  beforeEach(() => vi.clearAllMocks());

  it("fetches user overrides", async () => {
    mockFetchUserOverrides.mockResolvedValue([
      { id: "o1", formula_key: "test.f1", parameters: { c0: 0.5 }, created_at: "2026-01-01", updated_at: "2026-01-01" },
    ]);

    const { result } = renderHook(() => useUserOverrides(), { wrapper: createWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toHaveLength(1);
  });
});

describe("useUpdateOverride", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls updateUserOverride", async () => {
    const override = { id: "o1", formula_key: "test.f1", parameters: { c0: 0.5 }, created_at: "2026-01-01", updated_at: "2026-01-01" };
    mockUpdateUserOverride.mockResolvedValue(override);

    const { result } = renderHook(() => useUpdateOverride(), { wrapper: createWrapper() });

    result.current.mutate({ key: "test.f1", parameters: { c0: 0.5 } });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockUpdateUserOverride).toHaveBeenCalledWith("test.f1", { c0: 0.5 });
  });
});

describe("useDeleteOverride", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls deleteUserOverride", async () => {
    mockDeleteUserOverride.mockResolvedValue(undefined);

    const { result } = renderHook(() => useDeleteOverride(), { wrapper: createWrapper() });

    result.current.mutate("test.f1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockDeleteUserOverride).toHaveBeenCalledWith("test.f1");
  });
});

describe("useFormulaVersions", () => {
  beforeEach(() => vi.clearAllMocks());

  it("fetches versions for a formula key", async () => {
    mockFetchFormulaVersions.mockResolvedValue({
      versions: [
        {
          id: "v1", formula_id: "f1", version: 1,
          expression: "x+1", parameters: {}, latex: "x+1",
          change_summary: "initial", created_at: "2026-01-01",
        },
      ],
      current_version: 1,
    });

    const { result } = renderHook(() => useFormulaVersions("test.f1"), { wrapper: createWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.versions).toHaveLength(1);
  });

  it("does not fetch when disabled", () => {
    const { result } = renderHook(() => useFormulaVersions("test.f1", false), { wrapper: createWrapper() });
    expect(result.current.fetchStatus).toBe("idle");
  });
});

describe("useUpdateFormula", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls updateFormula", async () => {
    const formula = {
      id: "1", key: "test.f1", name: "F1", description: "d",
      expression: "x+2", parameters: {}, latex: "x+2", category: "c",
      validity_range_min: null, validity_range_max: null, source: "s",
      module: "test", is_system: true, version: 2, created_at: "2026-01-01", updated_at: "2026-01-02",
    };
    mockUpdateFormula.mockResolvedValue(formula);

    const { result } = renderHook(() => useUpdateFormula(), { wrapper: createWrapper() });

    result.current.mutate({ key: "test.f1", body: { expression: "x+2", change_summary: "" } });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockUpdateFormula).toHaveBeenCalledWith("test.f1", { expression: "x+2", change_summary: "" });
  });
});

describe("useRevertFormula", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls revertFormula", async () => {
    const formula = {
      id: "1", key: "test.f1", name: "F1", description: "d",
      expression: "x+1", parameters: {}, latex: "x+1", category: "c",
      validity_range_min: null, validity_range_max: null, source: "s",
      module: "test", is_system: true, version: 1, created_at: "2026-01-01", updated_at: "2026-01-02",
    };
    mockRevertFormula.mockResolvedValue(formula);

    const { result } = renderHook(() => useRevertFormula(), { wrapper: createWrapper() });

    result.current.mutate({ key: "test.f1", targetVersion: 1 });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockRevertFormula).toHaveBeenCalledWith("test.f1", 1);
  });
});

describe("usePreviewFormula", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls previewFormula", async () => {
    mockPreviewFormula.mockResolvedValue({
      result: 42,
      expression: "x+1",
      variables: { x: 41 },
    });

    const { result } = renderHook(() => usePreviewFormula(), { wrapper: createWrapper() });

    result.current.mutate({
      key: "test.f1",
      body: { variables: { x: 41 } },
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.result).toBe(42);
    expect(mockPreviewFormula).toHaveBeenCalledWith("test.f1", { variables: { x: 41 } });
  });
});
