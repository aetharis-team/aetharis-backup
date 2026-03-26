export function computeAbsoluteMag(apparentMag: number, parallax: number): number {
  if (parallax <= 0) return NaN;
  // M = m - 5 * log10(1000/parallax) + 5 = m + 5 * log10(parallax/1000) + 5
  return apparentMag + 5 * Math.log10(parallax / 1000) + 5;
}

// -- Colour indices ----------------------------------------------------------

export function colourIndex(mag1: unknown, mag2: unknown): number | null {
  if (typeof mag1 !== "number" || typeof mag2 !== "number") return null;
  if (!isFinite(mag1) || !isFinite(mag2)) return null;
  return mag1 - mag2;
}

// -- Magnitude -> Flux (Jy) conversion ---------------------------------------

// Zero-point fluxes in Jy for common photometric bands
const ZERO_POINTS: Record<string, { flux_jy: number; wavelength_um: number }> = {
  // Gaia
  phot_g_mean_mag:  { flux_jy: 3228.75, wavelength_um: 0.623 },
  phot_bp_mean_mag: { flux_jy: 3552.01, wavelength_um: 0.511 },
  phot_rp_mean_mag: { flux_jy: 2554.95, wavelength_um: 0.777 },
  // 2MASS
  j_mag:  { flux_jy: 1594, wavelength_um: 1.235 },
  h_mag:  { flux_jy: 1024, wavelength_um: 1.662 },
  k_mag:  { flux_jy: 666.7, wavelength_um: 2.159 },
  // SDSS
  sdss_u: { flux_jy: 3631, wavelength_um: 0.354 },
  sdss_g: { flux_jy: 3631, wavelength_um: 0.477 },
  sdss_r: { flux_jy: 3631, wavelength_um: 0.623 },
  sdss_i: { flux_jy: 3631, wavelength_um: 0.763 },
  sdss_z: { flux_jy: 3631, wavelength_um: 0.913 },
  // WISE
  w1_mag: { flux_jy: 309.54, wavelength_um: 3.368 },
  w2_mag: { flux_jy: 171.79, wavelength_um: 4.618 },
  w3_mag: { flux_jy: 31.674, wavelength_um: 12.082 },
  w4_mag: { flux_jy: 8.363, wavelength_um: 22.194 },
  // GALEX
  fuv_mag: { flux_jy: 3631, wavelength_um: 0.1528 },
  nuv_mag: { flux_jy: 3631, wavelength_um: 0.2271 },
  // Johnson (APASS/Hipparcos)
  apass_b:   { flux_jy: 4130, wavelength_um: 0.442 },
  apass_v:   { flux_jy: 3636, wavelength_um: 0.540 },
  hip_vmag:  { flux_jy: 3836, wavelength_um: 0.540 },
};

export interface SEDPoint {
  band: string;
  wavelength_um: number;
  flux_jy: number;
  error_jy: number | null;
}

export function magToFlux(band: string, mag: number, magError?: number | null): SEDPoint | null {
  const zp = ZERO_POINTS[band];
  if (!zp || !isFinite(mag)) return null;
  const flux_jy = zp.flux_jy * Math.pow(10, -0.4 * mag);
  const error_jy = magError != null && isFinite(magError)
    ? flux_jy * 0.4 * Math.LN10 * Math.abs(magError)
    : null;
  return { band, wavelength_um: zp.wavelength_um, flux_jy, error_jy };
}

export function getAvailableBands(): Record<string, { wavelength_um: number }> {
  const result: Record<string, { wavelength_um: number }> = {};
  for (const [band, info] of Object.entries(ZERO_POINTS)) {
    result[band] = { wavelength_um: info.wavelength_um };
  }
  return result;
}

// -- KDE (Kernel Density Estimation) -----------------------------------------

export function gaussianKDE(data: number[], bandwidth: number, nPoints: number = 200): { x: number; y: number }[] {
  if (data.length === 0) return [];

  const min = Math.min(...data);
  const max = Math.max(...data);
  if (min === max) return [];

  const padding = bandwidth * 3;
  const xMin = min - padding;
  const xMax = max + padding;
  const step = (xMax - xMin) / (nPoints - 1);
  const n = data.length;
  const result: { x: number; y: number }[] = [];

  for (let i = 0; i < nPoints; i++) {
    const x = xMin + i * step;
    let sum = 0;
    for (let j = 0; j < n; j++) {
      const z = (x - data[j]!) / bandwidth;
      sum += Math.exp(-0.5 * z * z);
    }
    const y = sum / (n * bandwidth * Math.sqrt(2 * Math.PI));
    result.push({ x, y });
  }

  return result;
}

// Silverman's rule of thumb for bandwidth
export function silvermanBandwidth(data: number[]): number {
  const n = data.length;
  if (n < 2) return 1;
  const mean = data.reduce((a, b) => a + b, 0) / n;
  const variance = data.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1);
  const std = Math.sqrt(variance);
  const sorted = [...data].sort((a, b) => a - b);
  const q1Idx = Math.floor(n * 0.25);
  const q3Idx = Math.floor(n * 0.75);
  const q1 = q1Idx < sorted.length ? sorted[q1Idx]! : 0;
  const q3 = q3Idx < sorted.length ? sorted[q3Idx]! : 0;
  const iqr = q3 - q1;
  const spread = Math.min(std, iqr / 1.34);
  return 0.9 * spread * Math.pow(n, -0.2);
}

// -- Blackbody ---------------------------------------------------------------

// Planck function: spectral radiance B(lambda, T) in Jy per steradian
// wavelength in um, temperature in K
export function planckFluxJy(wavelength_um: number, teff: number): number {
  const h = 6.626e-34;   // Planck constant (J*s)
  const c = 2.998e8;     // Speed of light (m/s)
  const k = 1.381e-23;   // Boltzmann constant (J/K)
  const lambda_m = wavelength_um * 1e-6;
  const exp_arg = (h * c) / (lambda_m * k * teff);
  if (exp_arg > 500) return 0; // Avoid overflow
  const B = (2 * h * c * c) / (Math.pow(lambda_m, 5) * (Math.exp(exp_arg) - 1));
  // Convert spectral radiance B_lambda to B_nu then to Jy
  const B_per_hz = B * (lambda_m * lambda_m) / c;
  return B_per_hz * 1e26;
}

// Scale a blackbody to match observed SED points (least squares in log space)
export function fitBlackbodyScale(
  wavelengths: number[],
  fluxes: number[],
  teff: number,
): number {
  let sumLogRatio = 0;
  let count = 0;
  for (let i = 0; i < wavelengths.length; i++) {
    const wl = wavelengths[i];
    const fl = fluxes[i];
    if (wl === undefined || fl === undefined) continue;
    const bbFlux = planckFluxJy(wl, teff);
    if (bbFlux > 0 && fl > 0) {
      sumLogRatio += Math.log(fl / bbFlux);
      count++;
    }
  }
  if (count === 0) return 1;
  return Math.exp(sumLogRatio / count);
}
