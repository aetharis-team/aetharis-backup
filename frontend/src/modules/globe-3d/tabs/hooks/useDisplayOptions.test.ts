import { describe, it, expect } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useDisplayOptions } from "./useDisplayOptions";

describe("useDisplayOptions", () => {
  it("returns default values (both true)", () => {
    const { result } = renderHook(() => useDisplayOptions());
    expect(result.current.showOrbits).toBe(true);
    expect(result.current.showLabels).toBe(true);
  });

  it("toggles orbits off", () => {
    const { result } = renderHook(() => useDisplayOptions());
    act(() => result.current.toggleOrbits(false));
    expect(result.current.showOrbits).toBe(false);
  });

  it("toggles labels off", () => {
    const { result } = renderHook(() => useDisplayOptions());
    act(() => result.current.toggleLabels(false));
    expect(result.current.showLabels).toBe(false);
  });

  it("toggles orbits back on", () => {
    const { result } = renderHook(() => useDisplayOptions());
    act(() => result.current.toggleOrbits(false));
    act(() => result.current.toggleOrbits(true));
    expect(result.current.showOrbits).toBe(true);
  });
});
