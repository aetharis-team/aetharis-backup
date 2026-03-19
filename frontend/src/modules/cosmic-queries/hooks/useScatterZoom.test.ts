import { describe, it, expect } from "vitest";
import { renderHook } from "@testing-library/react";
import { useScatterZoomConfig, DEFAULT_ZOOM_CONFIG } from "./useScatterZoom";

describe("useScatterZoomConfig", () => {
  it("returns defaults when no overrides", () => {
    const { result } = renderHook(() => useScatterZoomConfig());
    expect(result.current).toEqual({
      width: 700,
      height: 500,
      ...DEFAULT_ZOOM_CONFIG,
    });
  });

  it("overrides width and height", () => {
    const { result } = renderHook(() => useScatterZoomConfig({ width: 800, height: 600 }));
    expect(result.current.width).toBe(800);
    expect(result.current.height).toBe(600);
  });

  it("overrides scale limits", () => {
    const { result } = renderHook(() =>
      useScatterZoomConfig({ scaleXMin: 0.1, scaleXMax: 20 }),
    );
    expect(result.current.scaleXMin).toBe(0.1);
    expect(result.current.scaleXMax).toBe(20);
    // Other defaults preserved
    expect(result.current.scaleYMin).toBe(DEFAULT_ZOOM_CONFIG.scaleYMin);
    expect(result.current.scaleYMax).toBe(DEFAULT_ZOOM_CONFIG.scaleYMax);
  });

  it("DEFAULT_ZOOM_CONFIG has expected values", () => {
    expect(DEFAULT_ZOOM_CONFIG.scaleXMin).toBe(0.5);
    expect(DEFAULT_ZOOM_CONFIG.scaleXMax).toBe(10);
    expect(DEFAULT_ZOOM_CONFIG.scaleYMin).toBe(0.5);
    expect(DEFAULT_ZOOM_CONFIG.scaleYMax).toBe(10);
  });
});
