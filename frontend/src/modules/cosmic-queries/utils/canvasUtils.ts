// Canvas drawing utilities for cosmic-queries (pure functions, no React/Aladin deps)

export interface PMSource {
  ra: number;
  dec: number;
  pmra?: number;
  pmdec?: number;
  [key: string]: unknown;
}

export interface DrawPMVectorsOptions {
  sources: PMSource[];
  worldToPixel: (ra: number, dec: number) => [number, number] | null;
  fovDeg: number;
  canvasWidth: number;
  canvasHeight: number;
  maxSources?: number;
}

export function drawProperMotionVectors(
  ctx: CanvasRenderingContext2D,
  options: DrawPMVectorsOptions,
): void {
  const { sources, worldToPixel, fovDeg, canvasWidth, canvasHeight, maxSources = 500 } = options;

  // Scale: 1 mas/yr arrow length in pixels (proportional to zoom)
  const pixPerMasYr = Math.max(0.5, 50 / fovDeg);

  for (const src of sources.slice(0, maxSources)) {
    const pmra = src.pmra;
    const pmdec = src.pmdec;
    if (typeof pmra !== "number" || typeof pmdec !== "number") continue;
    if (!isFinite(pmra) || !isFinite(pmdec)) continue;

    const pix = worldToPixel(src.ra, src.dec);
    if (!pix || pix[0] < 0 || pix[0] > canvasWidth || pix[1] < 0 || pix[1] > canvasHeight) continue;

    const [px, py] = pix;
    const amplitude = Math.sqrt(pmra * pmra + pmdec * pmdec);
    if (amplitude < 0.01) continue;

    const decRad = src.dec * Math.PI / 180;
    const dx = pmra * Math.cos(decRad) * pixPerMasYr;
    const dy = -pmdec * pixPerMasYr; // Screen Y is inverted

    const endX = px + dx;
    const endY = py + dy;

    // Color by amplitude (blue=slow, red=fast)
    const t = Math.min(1, amplitude / 20);
    const r = Math.round(100 + 155 * t);
    const g = Math.round(150 * (1 - t));
    const b = Math.round(255 * (1 - t));

    ctx.beginPath();
    ctx.moveTo(px, py);
    ctx.lineTo(endX, endY);
    ctx.strokeStyle = `rgb(${r},${g},${b})`;
    ctx.lineWidth = 1.5;
    ctx.stroke();

    // Arrowhead
    const angle = Math.atan2(endY - py, endX - px);
    const headLen = 4;
    ctx.beginPath();
    ctx.moveTo(endX, endY);
    ctx.lineTo(endX - headLen * Math.cos(angle - 0.4), endY - headLen * Math.sin(angle - 0.4));
    ctx.moveTo(endX, endY);
    ctx.lineTo(endX - headLen * Math.cos(angle + 0.4), endY - headLen * Math.sin(angle + 0.4));
    ctx.stroke();
  }
}
