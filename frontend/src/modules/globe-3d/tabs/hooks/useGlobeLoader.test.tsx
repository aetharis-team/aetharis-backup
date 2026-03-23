import { describe, it, expect, vi } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import { useGlobeLoader } from "./useGlobeLoader";
import type { ReactNode } from "react";

function createWrapper() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <I18nextProvider i18n={testI18n}>
        <QueryClientProvider client={qc}>{children}</QueryClientProvider>
      </I18nextProvider>
    );
  };
}

function defaultOptions() {
  return {
    buildRequest: vi.fn((cat: string) => ({ category: cat, max_objects: 500, source: "celestrak" })),
    onCzmlLoad: vi.fn(),
    onEntitySelect: vi.fn(),
    filters: {
      category: "stations",
      setCategory: vi.fn(),
      searchQuery: "",
      maxObjects: 500,
      activeQuickFilter: null as string | null,
      setActiveQuickFilter: vi.fn(),
    },
  };
}

describe("useGlobeLoader", () => {
  it("returns default state", () => {
    const opts = defaultOptions();
    const { result } = renderHook(() => useGlobeLoader(opts), { wrapper: createWrapper() });
    expect(result.current.objectCount).toBeNull();
    expect(result.current.loadError).toBeNull();
    expect(result.current.showPanel).toBe(true);
    expect(result.current.isGenerating).toBe(false);
    expect(result.current.isLoadingTracked).toBe(false);
  });

  it("toggles panel visibility", () => {
    const opts = defaultOptions();
    const { result } = renderHook(() => useGlobeLoader(opts), { wrapper: createWrapper() });
    act(() => result.current.setShowPanel(false));
    expect(result.current.showPanel).toBe(false);
  });

  it("handleSearch does nothing when searchQuery is empty", () => {
    const opts = defaultOptions();
    const { result } = renderHook(() => useGlobeLoader(opts), { wrapper: createWrapper() });
    act(() => result.current.handleSearch());
    expect(opts.filters.setActiveQuickFilter).not.toHaveBeenCalled();
  });

  it("handleQuickFilter deactivates when same filter is active", () => {
    const opts = defaultOptions();
    opts.filters.activeQuickFilter = "stations";
    const { result } = renderHook(() => useGlobeLoader(opts), { wrapper: createWrapper() });
    act(() => result.current.handleQuickFilter("stations"));
    expect(opts.filters.setActiveQuickFilter).toHaveBeenCalledWith(null);
  });

  it("handleLoadCategory clears active quick filter", () => {
    const opts = defaultOptions();
    const { result } = renderHook(() => useGlobeLoader(opts), { wrapper: createWrapper() });
    act(() => result.current.handleLoadCategory());
    expect(opts.filters.setActiveQuickFilter).toHaveBeenCalledWith(null);
    expect(opts.buildRequest).toHaveBeenCalledWith("stations");
  });

  it("handleLoadTracked clears active quick filter", () => {
    const opts = defaultOptions();
    const { result } = renderHook(() => useGlobeLoader(opts), { wrapper: createWrapper() });
    act(() => result.current.handleLoadTracked());
    expect(opts.filters.setActiveQuickFilter).toHaveBeenCalledWith(null);
  });
});
