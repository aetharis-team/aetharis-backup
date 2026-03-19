import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import {
  useCosmicSelectionStore,
  useIsSelectionActive,
  useSelectedCount,
  useIsSourceSelected,
} from "./selectionStore";

describe("useCosmicSelectionStore", () => {
  beforeEach(() => {
    // Reset Zustand store between tests
    act(() => {
      useCosmicSelectionStore.setState({
        focusedSourceId: null,
        selectedSourceIds: {},
      });
    });
  });

  it("has correct initial state", () => {
    const state = useCosmicSelectionStore.getState();
    expect(state.focusedSourceId).toBeNull();
    expect(state.selectedSourceIds).toEqual({});
  });

  it("focusSource sets and clears focused ID", () => {
    act(() => useCosmicSelectionStore.getState().focusSource("star-42"));
    expect(useCosmicSelectionStore.getState().focusedSourceId).toBe("star-42");

    act(() => useCosmicSelectionStore.getState().focusSource(null));
    expect(useCosmicSelectionStore.getState().focusedSourceId).toBeNull();
  });

  it("selectSources populates selectedSourceIds as Record<string, true>", () => {
    act(() => useCosmicSelectionStore.getState().selectSources(["a", "b", "c"]));
    const ids = useCosmicSelectionStore.getState().selectedSourceIds;
    expect(ids).toEqual({ a: true, b: true, c: true });
  });

  it("selectSources replaces previous selection", () => {
    act(() => useCosmicSelectionStore.getState().selectSources(["a", "b"]));
    act(() => useCosmicSelectionStore.getState().selectSources(["x"]));
    expect(useCosmicSelectionStore.getState().selectedSourceIds).toEqual({ x: true });
  });

  it("clearSelection empties selectedSourceIds", () => {
    act(() => useCosmicSelectionStore.getState().selectSources(["a", "b"]));
    act(() => useCosmicSelectionStore.getState().clearSelection());
    expect(useCosmicSelectionStore.getState().selectedSourceIds).toEqual({});
  });
});

describe("derived selectors", () => {
  beforeEach(() => {
    act(() => {
      useCosmicSelectionStore.setState({
        focusedSourceId: null,
        selectedSourceIds: {},
      });
    });
  });

  it("useIsSelectionActive returns false when empty", () => {
    const { result } = renderHook(() => useIsSelectionActive());
    expect(result.current).toBe(false);
  });

  it("useIsSelectionActive returns true when sources selected", () => {
    act(() => useCosmicSelectionStore.getState().selectSources(["s1"]));
    const { result } = renderHook(() => useIsSelectionActive());
    expect(result.current).toBe(true);
  });

  it("useSelectedCount returns correct count", () => {
    act(() => useCosmicSelectionStore.getState().selectSources(["a", "b", "c"]));
    const { result } = renderHook(() => useSelectedCount());
    expect(result.current).toBe(3);
  });

  it("useIsSourceSelected returns true for selected source", () => {
    act(() => useCosmicSelectionStore.getState().selectSources(["star-1", "star-2"]));
    const { result: r1 } = renderHook(() => useIsSourceSelected("star-1"));
    const { result: r2 } = renderHook(() => useIsSourceSelected("star-99"));
    expect(r1.current).toBe(true);
    expect(r2.current).toBe(false);
  });
});
