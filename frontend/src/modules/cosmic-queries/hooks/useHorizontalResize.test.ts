import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useHorizontalResize } from "./useHorizontalResize";

describe("useHorizontalResize", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  const defaultOpts = {
    storageKey: "test:horizontal",
    defaultLeftPercent: 50,
    minLeftPx: 360,
    minRightPx: 360,
  };

  it("initializes with default left percent", () => {
    const { result } = renderHook(() => useHorizontalResize(defaultOpts));
    expect(result.current.leftPercent).toBe(50);
  });

  it("restores from localStorage", () => {
    localStorage.setItem("test:horizontal", JSON.stringify({ leftPercent: 65 }));
    const { result } = renderHook(() => useHorizontalResize(defaultOpts));
    expect(result.current.leftPercent).toBe(65);
  });

  it("clamps restored percent to min/max (20-80)", () => {
    localStorage.setItem("test:horizontal", JSON.stringify({ leftPercent: 95 }));
    const { result } = renderHook(() => useHorizontalResize(defaultOpts));
    expect(result.current.leftPercent).toBe(80);
  });

  it("clamps low values to 20", () => {
    localStorage.setItem("test:horizontal", JSON.stringify({ leftPercent: 5 }));
    const { result } = renderHook(() => useHorizontalResize(defaultOpts));
    expect(result.current.leftPercent).toBe(20);
  });

  it("handles invalid localStorage gracefully", () => {
    localStorage.setItem("test:horizontal", "not-json");
    const { result } = renderHook(() => useHorizontalResize(defaultOpts));
    expect(result.current.leftPercent).toBe(50);
  });

  it("handleDragDoubleClick resets to default", () => {
    localStorage.setItem("test:horizontal", JSON.stringify({ leftPercent: 70 }));
    const { result } = renderHook(() => useHorizontalResize(defaultOpts));
    expect(result.current.leftPercent).toBe(70);

    act(() => result.current.handleDragDoubleClick());
    expect(result.current.leftPercent).toBe(50);
  });

  it("persists state to localStorage on change", () => {
    const { result } = renderHook(() => useHorizontalResize(defaultOpts));
    act(() => result.current.handleDragDoubleClick());

    const stored = JSON.parse(localStorage.getItem("test:horizontal")!);
    expect(stored.leftPercent).toBe(50);
  });
});
