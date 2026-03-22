/**
 * Returns a hex color based on a discovery score threshold.
 *
 * - score > 70 : red (#f85149) -- high interest
 * - score > 40 : amber (#d29922) -- moderate interest
 * - otherwise  : green (#3fb950) -- low interest
 */
export function scoreColor(score: number): string {
  if (score > 70) return "#f85149";
  if (score > 40) return "#d29922";
  return "#3fb950";
}
