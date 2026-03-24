import { describe, it, expect } from "vitest";
import {
  createChartDimensions,
  DEFAULT_MARGIN,
  DEFAULT_WIDTH,
  DEFAULT_HEIGHT,
  spectralColor,
  pointRadius,
  BAND_COLORS,
  SEVERITY_COLORS,
  NORMAL_COLOR,
} from "./chartConstants";

// -- createChartDimensions ----------------------------------------------------

describe("createChartDimensions", () => {
  it("returns defaults when no overrides provided", () => {
    const dims = createChartDimensions();
    expect(dims.margin).toEqual(DEFAULT_MARGIN);
    expect(dims.width).toBe(DEFAULT_WIDTH);
    expect(dims.height).toBe(DEFAULT_HEIGHT);
    expect(dims.innerW).toBe(DEFAULT_WIDTH - DEFAULT_MARGIN.left - DEFAULT_MARGIN.right);
    expect(dims.innerH).toBe(DEFAULT_HEIGHT - DEFAULT_MARGIN.top - DEFAULT_MARGIN.bottom);
  });

  it("applies full overrides", () => {
    const dims = createChartDimensions({
      margin: { top: 10, right: 10, bottom: 30, left: 40 },
      width: 800,
      height: 600,
    });
    expect(dims.margin).toEqual({ top: 10, right: 10, bottom: 30, left: 40 });
    expect(dims.width).toBe(800);
    expect(dims.height).toBe(600);
    expect(dims.innerW).toBe(800 - 10 - 40);
    expect(dims.innerH).toBe(600 - 10 - 30);
  });

  it("applies partial margin override, keeping other defaults", () => {
    const dims = createChartDimensions({ margin: { top: 5 } });
    expect(dims.margin.top).toBe(5);
    expect(dims.margin.right).toBe(DEFAULT_MARGIN.right);
    expect(dims.margin.bottom).toBe(DEFAULT_MARGIN.bottom);
    expect(dims.margin.left).toBe(DEFAULT_MARGIN.left);
    expect(dims.innerH).toBe(DEFAULT_HEIGHT - 5 - DEFAULT_MARGIN.bottom);
  });
});

// -- spectralColor ------------------------------------------------------------

describe("spectralColor", () => {
  it("returns a string for all ranges", () => {
    expect(typeof spectralColor(-1)).toBe("string");
    expect(typeof spectralColor(0)).toBe("string");
    expect(typeof spectralColor(0.5)).toBe("string");
    expect(typeof spectralColor(1.5)).toBe("string");
  });

  it("returns blue for negative bp_rp (O/B stars)", () => {
    expect(spectralColor(-0.5)).toBe("#9bb0ff");
  });

  it("returns red-orange for high bp_rp (M stars)", () => {
    expect(spectralColor(2.0)).toBe("#ffaa6f");
  });

  it("returns correct color at boundary values", () => {
    // bp_rp exactly 0 -> falls into second bucket (>= 0, < 0.3)
    expect(spectralColor(0)).toBe("#aabfff");
    // bp_rp exactly 1.4 -> falls into last bucket (>= 1.4)
    expect(spectralColor(1.4)).toBe("#ffaa6f");
  });
});

// -- pointRadius --------------------------------------------------------------

describe("pointRadius", () => {
  it("returns a number", () => {
    expect(typeof pointRadius(5)).toBe("number");
  });

  it("clamps to minimum of 2", () => {
    // Very faint star (high absMag) -> formula gives small value
    expect(pointRadius(100)).toBe(2);
  });

  it("clamps to maximum of 6", () => {
    // Very bright star (negative absMag) -> formula gives large value
    expect(pointRadius(-10)).toBe(6);
  });

  it("returns intermediate value for typical magnitude", () => {
    const r = pointRadius(5);
    expect(r).toBeGreaterThanOrEqual(2);
    expect(r).toBeLessThanOrEqual(6);
  });
});

// -- BAND_COLORS --------------------------------------------------------------

describe("BAND_COLORS", () => {
  it("has entries for Gaia bands", () => {
    expect(BAND_COLORS.phot_g_mean_mag).toBeDefined();
    expect(BAND_COLORS.phot_bp_mean_mag).toBeDefined();
    expect(BAND_COLORS.phot_rp_mean_mag).toBeDefined();
  });

  it("has entries for 2MASS bands", () => {
    expect(BAND_COLORS.j_mag).toBeDefined();
    expect(BAND_COLORS.h_mag).toBeDefined();
    expect(BAND_COLORS.k_mag).toBeDefined();
  });
});

// -- SEVERITY_COLORS / NORMAL_COLOR -------------------------------------------

describe("SEVERITY_COLORS", () => {
  it("has entries for all severity levels", () => {
    expect(SEVERITY_COLORS.high).toBe("#f85149");
    expect(SEVERITY_COLORS.medium).toBe("#d29922");
    expect(SEVERITY_COLORS.low).toBe("#e3a547");
  });
});

describe("NORMAL_COLOR", () => {
  it("is the expected green", () => {
    expect(NORMAL_COLOR).toBe("#3fb950");
  });
});
