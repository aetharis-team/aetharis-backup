import { describe, it, expect, vi, beforeEach } from "vitest";
import { drawProperMotionVectors } from "./canvasUtils";
import type { DrawPMVectorsOptions, PMSource } from "./canvasUtils";

function createMockCtx() {
  return {
    beginPath: vi.fn(),
    moveTo: vi.fn(),
    lineTo: vi.fn(),
    stroke: vi.fn(),
    strokeStyle: "",
    lineWidth: 0,
  } as unknown as CanvasRenderingContext2D;
}

function createWorldToPixel(mapping: Map<string, [number, number] | null>) {
  return (ra: number, dec: number): [number, number] | null => {
    const key = `${ra},${dec}`;
    return mapping.get(key) ?? null;
  };
}

describe("drawProperMotionVectors", () => {
  let ctx: CanvasRenderingContext2D;

  beforeEach(() => {
    ctx = createMockCtx();
  });

  it("draws line and arrowhead for source with valid proper motion", () => {
    const sources: PMSource[] = [
      { ra: 10, dec: 20, pmra: 5, pmdec: -3 },
    ];
    const mapping = new Map<string, [number, number]>([["10,20", [200, 300]]]);

    const options: DrawPMVectorsOptions = {
      sources,
      worldToPixel: createWorldToPixel(mapping),
      fovDeg: 1,
      canvasWidth: 800,
      canvasHeight: 600,
    };

    drawProperMotionVectors(ctx, options);

    // Two beginPath calls: one for line, one for arrowhead
    expect(ctx.beginPath).toHaveBeenCalledTimes(2);
    expect(ctx.moveTo).toHaveBeenCalled();
    expect(ctx.lineTo).toHaveBeenCalled();
    expect(ctx.stroke).toHaveBeenCalledTimes(2);
  });

  it("skips sources without pmra or pmdec", () => {
    const sources: PMSource[] = [
      { ra: 10, dec: 20 },
      { ra: 15, dec: 25, pmra: 5 },
      { ra: 20, dec: 30, pmdec: -3 },
    ];
    const mapping = new Map<string, [number, number]>([
      ["10,20", [100, 100]],
      ["15,25", [200, 200]],
      ["20,30", [300, 300]],
    ]);

    const options: DrawPMVectorsOptions = {
      sources,
      worldToPixel: createWorldToPixel(mapping),
      fovDeg: 1,
      canvasWidth: 800,
      canvasHeight: 600,
    };

    drawProperMotionVectors(ctx, options);
    expect(ctx.beginPath).not.toHaveBeenCalled();
  });

  it("skips sources whose pixel coords are outside canvas bounds", () => {
    const sources: PMSource[] = [
      { ra: 10, dec: 20, pmra: 5, pmdec: -3 },
    ];
    const mapping = new Map<string, [number, number]>([["10,20", [900, 700]]]);

    const options: DrawPMVectorsOptions = {
      sources,
      worldToPixel: createWorldToPixel(mapping),
      fovDeg: 1,
      canvasWidth: 800,
      canvasHeight: 600,
    };

    drawProperMotionVectors(ctx, options);
    expect(ctx.beginPath).not.toHaveBeenCalled();
  });

  it("skips sources where worldToPixel returns null", () => {
    const sources: PMSource[] = [
      { ra: 10, dec: 20, pmra: 5, pmdec: -3 },
    ];
    const mapping = new Map<string, [number, number] | null>([["10,20", null]]);

    const options: DrawPMVectorsOptions = {
      sources,
      worldToPixel: createWorldToPixel(mapping),
      fovDeg: 1,
      canvasWidth: 800,
      canvasHeight: 600,
    };

    drawProperMotionVectors(ctx, options);
    expect(ctx.beginPath).not.toHaveBeenCalled();
  });

  it("skips sources with very small amplitude (< 0.01)", () => {
    const sources: PMSource[] = [
      { ra: 10, dec: 20, pmra: 0.001, pmdec: 0.001 },
    ];
    const mapping = new Map<string, [number, number]>([["10,20", [200, 300]]]);

    const options: DrawPMVectorsOptions = {
      sources,
      worldToPixel: createWorldToPixel(mapping),
      fovDeg: 1,
      canvasWidth: 800,
      canvasHeight: 600,
    };

    drawProperMotionVectors(ctx, options);
    expect(ctx.beginPath).not.toHaveBeenCalled();
  });

  it("respects maxSources limit", () => {
    const sources: PMSource[] = Array.from({ length: 10 }, (_, i) => ({
      ra: i,
      dec: i,
      pmra: 5,
      pmdec: -3,
    }));
    const mapping = new Map<string, [number, number]>(
      sources.map((s) => [`${s.ra},${s.dec}`, [200 + s.ra * 10, 300 + s.dec * 10]]),
    );

    const options: DrawPMVectorsOptions = {
      sources,
      worldToPixel: createWorldToPixel(mapping),
      fovDeg: 1,
      canvasWidth: 800,
      canvasHeight: 600,
      maxSources: 3,
    };

    drawProperMotionVectors(ctx, options);
    // 3 sources * 2 beginPath calls each (line + arrowhead) = 6
    expect(ctx.beginPath).toHaveBeenCalledTimes(6);
  });

  it("skips sources with non-finite pmra/pmdec", () => {
    const sources: PMSource[] = [
      { ra: 10, dec: 20, pmra: NaN, pmdec: 5 },
      { ra: 15, dec: 25, pmra: 5, pmdec: Infinity },
    ];
    const mapping = new Map<string, [number, number]>([
      ["10,20", [200, 300]],
      ["15,25", [400, 300]],
    ]);

    const options: DrawPMVectorsOptions = {
      sources,
      worldToPixel: createWorldToPixel(mapping),
      fovDeg: 1,
      canvasWidth: 800,
      canvasHeight: 600,
    };

    drawProperMotionVectors(ctx, options);
    expect(ctx.beginPath).not.toHaveBeenCalled();
  });
});
