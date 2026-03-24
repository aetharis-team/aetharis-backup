import { useMemo } from "react";

interface ScatterZoomConfig {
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
  const { width, height, scaleXMin, scaleXMax, scaleYMin, scaleYMax } = overrides;
  return useMemo(
    () => ({
      width: width ?? 700,
      height: height ?? 500,
      scaleXMin: scaleXMin ?? DEFAULT_ZOOM_CONFIG.scaleXMin,
      scaleXMax: scaleXMax ?? DEFAULT_ZOOM_CONFIG.scaleXMax,
      scaleYMin: scaleYMin ?? DEFAULT_ZOOM_CONFIG.scaleYMin,
      scaleYMax: scaleYMax ?? DEFAULT_ZOOM_CONFIG.scaleYMax,
    }),
    [width, height, scaleXMin, scaleXMax, scaleYMin, scaleYMax],
  );
}
