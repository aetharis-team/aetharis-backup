import { useCallback, useMemo, useState } from "react";
import type { InteractionMode } from "../types";

interface PixelPoint {
  x: number;
  y: number;
}

export interface RectangleSelectOptions<T> {
  interactionMode: InteractionMode;
  svgRef: React.RefObject<SVGSVGElement | null>;
  margin: { top: number; left: number };
  xScale: { invert: (px: number) => number };
  yScale: { invert: (px: number) => number };
  data: readonly T[];
  getX: (point: T) => number;
  getY: (point: T) => number;
  getId: (point: T) => string | undefined;
  onSelect?: (ids: string[]) => void;
  zoom?: { applyInverseToPoint: (pt: PixelPoint) => PixelPoint };
}

export interface RectangleSelectResult {
  selectionRect: { x: number; y: number; width: number; height: number } | null;
  handleMouseDown: (e: React.MouseEvent) => void;
  handleMouseMove: (e: React.MouseEvent) => void;
  handleMouseUp: () => void;
}

export function useRectangleSelect<T>(options: RectangleSelectOptions<T>): RectangleSelectResult {
  const { interactionMode, svgRef, margin, xScale, yScale, data, getX, getY, getId, onSelect, zoom } = options;

  const [rectStart, setRectStart] = useState<PixelPoint | null>(null);
  const [rectEnd, setRectEnd] = useState<PixelPoint | null>(null);

  const getSvgPoint = useCallback(
    (e: React.MouseEvent): PixelPoint | null => {
      const svg = svgRef.current;
      if (!svg) return null;
      const rect = svg.getBoundingClientRect();
      return {
        x: e.clientX - rect.left - margin.left,
        y: e.clientY - rect.top - margin.top,
      };
    },
    [svgRef, margin.left, margin.top],
  );

  const handleMouseDown = useCallback(
    (e: React.MouseEvent) => {
      if (interactionMode !== "select") return;
      const pt = getSvgPoint(e);
      if (pt) {
        setRectStart(pt);
        setRectEnd(pt);
      }
    },
    [interactionMode, getSvgPoint],
  );

  const handleMouseMove = useCallback(
    (e: React.MouseEvent) => {
      if (interactionMode !== "select" || !rectStart) return;
      const pt = getSvgPoint(e);
      if (pt) setRectEnd(pt);
    },
    [interactionMode, rectStart, getSvgPoint],
  );

  const handleMouseUp = useCallback(() => {
    if (interactionMode !== "select" || !rectStart || !rectEnd || !onSelect) {
      setRectStart(null);
      setRectEnd(null);
      return;
    }

    const rawP1 = { x: Math.min(rectStart.x, rectEnd.x), y: Math.min(rectStart.y, rectEnd.y) };
    const rawP2 = { x: Math.max(rectStart.x, rectEnd.x), y: Math.max(rectStart.y, rectEnd.y) };

    // When zoomed, screen pixels don't match data-space pixels -- apply inverse transform
    const p1 = zoom ? zoom.applyInverseToPoint(rawP1) : rawP1;
    const p2 = zoom ? zoom.applyInverseToPoint(rawP2) : rawP2;

    const dataX1 = xScale.invert(p1.x);
    const dataX2 = xScale.invert(p2.x);
    const dataY1 = yScale.invert(p1.y);
    const dataY2 = yScale.invert(p2.y);

    const minX = Math.min(dataX1, dataX2);
    const maxX = Math.max(dataX1, dataX2);
    const minY = Math.min(dataY1, dataY2);
    const maxY = Math.max(dataY1, dataY2);

    const matchedIds: string[] = [];
    for (const point of data) {
      const id = getId(point);
      if (id != null && getX(point) >= minX && getX(point) <= maxX && getY(point) >= minY && getY(point) <= maxY) {
        matchedIds.push(id);
      }
    }

    if (matchedIds.length > 0) {
      onSelect(matchedIds);
    }

    setRectStart(null);
    setRectEnd(null);
  }, [interactionMode, rectStart, rectEnd, xScale, yScale, data, getX, getY, getId, onSelect, zoom]);

  const selectionRect = useMemo(() => {
    if (!rectStart || !rectEnd) return null;
    return {
      x: Math.min(rectStart.x, rectEnd.x),
      y: Math.min(rectStart.y, rectEnd.y),
      width: Math.abs(rectEnd.x - rectStart.x),
      height: Math.abs(rectEnd.y - rectStart.y),
    };
  }, [rectStart, rectEnd]);

  return { selectionRect, handleMouseDown, handleMouseMove, handleMouseUp };
}
