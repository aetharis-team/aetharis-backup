import { useMemo } from "react";

export interface ScatterZoomConfig {
  width: number;
  height: number;
  scaleXMin?: number;
  scaleXMax?: number;
  scaleYMin?: number;
  scaleYMax?: number;
}

export const DEFAULT_ZOOM_CONFIG: Omit<ScatterZoomConfig, "width" | "height"> = {
  scaleXMin: 0.5,
  scaleXMax: 10,
  scaleYMin: 0.5,
  scaleYMax: 10,
};

export function useScatterZoomConfig(overrides: Partial<ScatterZoomConfig> = {}): ScatterZoomConfig {
  return useMemo(
    () => ({
      width: overrides.width ?? 700,
      height: overrides.height ?? 500,
      ...DEFAULT_ZOOM_CONFIG,
      ...overrides,
    }),
    [overrides.width, overrides.height, overrides.scaleXMin, overrides.scaleXMax, overrides.scaleYMin, overrides.scaleYMax],
  );
}
