export function computeAbsoluteMag(apparentMag: number, parallax: number): number {
  // M = m - 5 * log10(1000/parallax) + 5 = m + 5 * log10(parallax/1000) + 5
  return apparentMag + 5 * Math.log10(parallax / 1000) + 5;
}
