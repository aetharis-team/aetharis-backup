import { describe, it, expect } from "vitest";
import {
  computeAbsoluteMag,
  colourIndex,
  magToFlux,
  getAvailableBands,
  gaussianKDE,
  silvermanBandwidth,
  planckFluxJy,
  fitBlackbodyScale,
} from "./astronomyUtils";

// -- computeAbsoluteMag -------------------------------------------------------

describe("computeAbsoluteMag", () => {
  it("computes correct absolute magnitude from distance modulus", () => {
    // Sun: m=−26.74, parallax=1000 mas (by definition at 1 pc -> no distance modulus)
    // M = m + 5*log10(parallax/1000) + 5
    // At parallax=100 mas (10 pc): M = m + 5*log10(0.1) + 5 = m + 0
    const result = computeAbsoluteMag(4.83, 100);
    expect(result).toBeCloseTo(4.83, 2);
  });

  it("handles large parallax (nearby star)", () => {
    // parallax=1000 mas -> 1 pc: M = m + 5*log10(1) + 5 = m + 5
    const result = computeAbsoluteMag(0, 1000);
    expect(result).toBeCloseTo(5, 10);
  });

  it("handles small parallax (distant star)", () => {
    // parallax=10 mas -> 100 pc: M = m + 5*log10(0.01) + 5 = m - 5
    const result = computeAbsoluteMag(10, 10);
    expect(result).toBeCloseTo(5, 2);
  });

  it("returns NaN for zero parallax", () => {
    expect(computeAbsoluteMag(10, 0)).toBeNaN();
  });

  it("returns NaN for negative parallax", () => {
    expect(computeAbsoluteMag(10, -0.5)).toBeNaN();
  });
});

// -- colourIndex --------------------------------------------------------------

describe("colourIndex", () => {
  it("returns difference of two magnitudes", () => {
    expect(colourIndex(0.5, 1.2)).toBeCloseTo(-0.7, 10);
  });

  it("returns null for non-number inputs", () => {
    expect(colourIndex(null, 1)).toBeNull();
    expect(colourIndex(1, undefined)).toBeNull();
    expect(colourIndex("a", "b")).toBeNull();
  });

  it("returns null for non-finite values", () => {
    expect(colourIndex(Infinity, 1)).toBeNull();
    expect(colourIndex(1, NaN)).toBeNull();
  });
});

// -- magToFlux ----------------------------------------------------------------

describe("magToFlux", () => {
  it("converts magnitude 0 to zero-point flux", () => {
    const result = magToFlux("phot_g_mean_mag", 0);
    expect(result).not.toBeNull();
    expect(result!.flux_jy).toBeCloseTo(3228.75, 1);
    expect(result!.wavelength_um).toBe(0.623);
    expect(result!.band).toBe("phot_g_mean_mag");
    expect(result!.error_jy).toBeNull();
  });

  it("applies magnitude-flux relation correctly", () => {
    // mag=5 -> flux = F0 * 10^(-0.4*5) = F0 * 0.01
    const result = magToFlux("phot_g_mean_mag", 5);
    expect(result!.flux_jy).toBeCloseTo(3228.75 * 0.01, 2);
  });

  it("computes error propagation when magError is provided", () => {
    const result = magToFlux("phot_g_mean_mag", 10, 0.05);
    expect(result!.error_jy).not.toBeNull();
    // error_jy = flux * 0.4 * ln(10) * |magError|
    const expectedFlux = 3228.75 * Math.pow(10, -0.4 * 10);
    const expectedError = expectedFlux * 0.4 * Math.LN10 * 0.05;
    expect(result!.error_jy).toBeCloseTo(expectedError, 10);
  });

  it("returns null for unknown band", () => {
    expect(magToFlux("unknown_band", 5)).toBeNull();
  });

  it("returns null for non-finite magnitude", () => {
    expect(magToFlux("phot_g_mean_mag", NaN)).toBeNull();
    expect(magToFlux("phot_g_mean_mag", Infinity)).toBeNull();
  });

  it("GALEX FUV uses wavelength 0.1528 um (Morrissey+ 2007)", () => {
    const sed = magToFlux("fuv_mag", 0);
    expect(sed!.wavelength_um).toBe(0.1528);
  });

  it("GALEX NUV uses wavelength 0.2271 um (Morrissey+ 2007)", () => {
    const sed = magToFlux("nuv_mag", 0);
    expect(sed!.wavelength_um).toBe(0.2271);
  });

  it("Johnson B (APASS) uses zero point 4130 Jy (Bessell+ 1998)", () => {
    const sed = magToFlux("apass_b", 0);
    expect(sed!.flux_jy).toBeCloseTo(4130, 0);
  });

  it("Hipparcos Hp uses zero point 3836 Jy (Bessell & Murphy 2012)", () => {
    const sed = magToFlux("hip_vmag", 0);
    expect(sed!.flux_jy).toBeCloseTo(3836, 0);
  });
});

// -- getAvailableBands --------------------------------------------------------

describe("getAvailableBands", () => {
  it("returns all photometric bands with wavelengths", () => {
    const bands = getAvailableBands();
    expect(Object.keys(bands).length).toBeGreaterThanOrEqual(20);
    expect(bands.phot_g_mean_mag).toEqual({ wavelength_um: 0.623 });
    expect(bands.j_mag).toEqual({ wavelength_um: 1.235 });
  });

  it("does not expose zero-point flux values", () => {
    const bands = getAvailableBands();
    const firstBand = Object.values(bands)[0]!;
    expect(firstBand).not.toHaveProperty("flux_jy");
  });
});

// -- gaussianKDE --------------------------------------------------------------

describe("gaussianKDE", () => {
  it("returns empty array for empty data", () => {
    expect(gaussianKDE([], 1)).toEqual([]);
  });

  it("returns empty array for single-value data (min === max)", () => {
    expect(gaussianKDE([5, 5, 5], 1)).toEqual([]);
  });

  it("returns correct number of points", () => {
    const result = gaussianKDE([1, 2, 3, 4, 5], 0.5, 100);
    expect(result).toHaveLength(100);
  });

  it("produces a proper density (all y >= 0)", () => {
    const result = gaussianKDE([1, 2, 3, 4, 5], 0.5);
    for (const point of result) {
      expect(point.y).toBeGreaterThanOrEqual(0);
    }
  });

  it("has peak near data concentration", () => {
    // Data clustered around 5
    const data = [4.8, 4.9, 5.0, 5.0, 5.1, 5.2, 10];
    const result = gaussianKDE(data, 0.3, 200);
    const peak = result.reduce((a, b) => (a.y > b.y ? a : b));
    expect(peak.x).toBeGreaterThan(4);
    expect(peak.x).toBeLessThan(6);
  });
});

// -- silvermanBandwidth -------------------------------------------------------

describe("silvermanBandwidth", () => {
  it("returns 1 for fewer than 2 data points", () => {
    expect(silvermanBandwidth([])).toBe(1);
    expect(silvermanBandwidth([42])).toBe(1);
  });

  it("returns a positive bandwidth for normal data", () => {
    const data = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
    const bw = silvermanBandwidth(data);
    expect(bw).toBeGreaterThan(0);
  });

  it("scales with data spread", () => {
    const narrow = [1, 1.1, 1.2, 1.3, 1.4, 1.5];
    const wide = [1, 10, 20, 30, 40, 50];
    expect(silvermanBandwidth(wide)).toBeGreaterThan(silvermanBandwidth(narrow));
  });
});

// -- planckFluxJy -------------------------------------------------------------

describe("planckFluxJy", () => {
  it("returns 0 for extreme Wien regime (overflow guard)", () => {
    // Very short wavelength + low temperature -> exp_arg > 500
    expect(planckFluxJy(0.001, 100)).toBe(0);
  });

  it("returns positive flux for reasonable stellar parameters", () => {
    // Sun-like: peak near 0.5 um at 5778 K
    const flux = planckFluxJy(0.5, 5778);
    expect(flux).toBeGreaterThan(0);
  });

  it("peaks at expected wavelength for given temperature (Wien's law for B_nu)", () => {
    // planckFluxJy returns B_nu (Jy), not B_lambda.
    // Wien peak for B_nu: lambda_max ~ 5.1e6 / T (nm) -> ~0.88 um for 5778K
    const fluxes = [0.3, 0.5, 0.7, 0.8, 0.9, 1.0, 1.2, 1.5].map((wl) => ({
      wl,
      flux: planckFluxJy(wl, 5778),
    }));
    const peak = fluxes.reduce((a, b) => (a.flux > b.flux ? a : b));
    expect(peak.wl).toBeGreaterThanOrEqual(0.8);
    expect(peak.wl).toBeLessThanOrEqual(1.0);
  });
});

// -- fitBlackbodyScale --------------------------------------------------------

describe("fitBlackbodyScale", () => {
  it("returns 1 when no valid points", () => {
    expect(fitBlackbodyScale([], [], 5778)).toBe(1);
  });

  it("returns scale ~1 when observed matches blackbody", () => {
    // Generate synthetic SED from blackbody at 5778K
    const wavelengths = [0.4, 0.5, 0.6, 0.8, 1.0];
    const fluxes = wavelengths.map((wl) => planckFluxJy(wl, 5778));
    const scale = fitBlackbodyScale(wavelengths, fluxes, 5778);
    expect(scale).toBeCloseTo(1, 5);
  });

  it("returns correct scale for uniformly scaled SED", () => {
    const wavelengths = [0.4, 0.5, 0.6, 0.8, 1.0];
    const scaleFactor = 1e-10;
    const fluxes = wavelengths.map((wl) => planckFluxJy(wl, 5778) * scaleFactor);
    const scale = fitBlackbodyScale(wavelengths, fluxes, 5778);
    expect(scale).toBeCloseTo(scaleFactor, 15);
  });

  it("skips undefined entries gracefully", () => {
    const wavelengths = [0.5, undefined as unknown as number, 0.8];
    const fluxes = [planckFluxJy(0.5, 5778), undefined as unknown as number, planckFluxJy(0.8, 5778)];
    const scale = fitBlackbodyScale(wavelengths, fluxes, 5778);
    expect(scale).toBeCloseTo(1, 5);
  });
});
