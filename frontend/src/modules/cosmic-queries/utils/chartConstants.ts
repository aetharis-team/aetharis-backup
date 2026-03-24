// Chart dimension factory and visual constants for cosmic-queries charts

import type { AnomalySeverity } from "../types";

export interface ChartMargin {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

export interface ChartDimensions {
  margin: ChartMargin;
  width: number;
  height: number;
  innerW: number;
  innerH: number;
}

export const DEFAULT_MARGIN: ChartMargin = { top: 20, right: 20, bottom: 50, left: 60 };
export const DEFAULT_WIDTH = 650;
export const DEFAULT_HEIGHT = 500;

export function createChartDimensions(overrides?: {
  margin?: Partial<ChartMargin>;
  width?: number;
  height?: number;
}): ChartDimensions {
  const margin = { ...DEFAULT_MARGIN, ...overrides?.margin };
  const width = overrides?.width ?? DEFAULT_WIDTH;
  const height = overrides?.height ?? DEFAULT_HEIGHT;
  return {
    margin,
    width,
    height,
    innerW: width - margin.left - margin.right,
    innerH: height - margin.top - margin.bottom,
  };
}

// Spectral type color gradient (OBAFGKM: blue -> white -> yellow -> orange -> red)
export function spectralColor(bpRp: number): string {
  if (bpRp < 0) return "#9bb0ff";       // O/B - blue
  if (bpRp < 0.3) return "#aabfff";     // A - blue-white
  if (bpRp < 0.6) return "#cad7ff";     // F - white
  if (bpRp < 0.8) return "#f8f7ff";     // G - yellow-white
  if (bpRp < 1.0) return "#fff4ea";     // K early - light yellow
  if (bpRp < 1.4) return "#ffd2a1";     // K late - orange
  return "#ffaa6f";                       // M - red-orange
}

// Point size scaled by magnitude (brighter = larger)
export function pointRadius(absMag: number): number {
  return Math.max(2, Math.min(6, 8 - absMag * 0.4));
}

// Color by catalog family
export const BAND_COLORS: Record<string, string> = {
  phot_g_mean_mag: "#4a9eff",
  phot_bp_mean_mag: "#4a9eff",
  phot_rp_mean_mag: "#4a9eff",
  j_mag: "#3fb950",
  h_mag: "#3fb950",
  k_mag: "#3fb950",
  sdss_u: "#f0883e",
  sdss_g: "#f0883e",
  sdss_r: "#f0883e",
  sdss_i: "#f0883e",
  sdss_z: "#f0883e",
  w1_mag: "#f85149",
  w2_mag: "#f85149",
  w3_mag: "#f85149",
  w4_mag: "#f85149",
  fuv_mag: "#a371f7",
  nuv_mag: "#a371f7",
  apass_b: "#d2a8ff",
  apass_v: "#d2a8ff",
  hip_vmag: "#d2a8ff",
};

export const SEVERITY_COLORS: Record<AnomalySeverity, string> = {
  high: "#f85149",
  medium: "#d29922",
  low: "#e3a547",
};
export const NORMAL_COLOR = "#3fb950";
