import { useState, useCallback, useMemo, useRef } from "react";
import type { ScaleLinear } from "d3-scale";
import type { InteractionMode } from "../types";

interface RectangleSelectOptions {
  interactionMode: InteractionMode;
  xScale: ScaleLinear<number, number>;
  yScale: ScaleLinear<number, number>;
  margin: { top: number; left: number };
  onSelect: (dataRect: { x1: number; x2: number; y1: number; y2: number }) => void;
}

export function useRectangleSelect({
  interactionMode,
  xScale,
  yScale,
  margin,
  onSelect,
}: RectangleSelectOptions) {
  const [rectStart, setRectStart] = useState<{ x: number; y: number } | null>(null);
  const [rectEnd, setRectEnd] = useState<{ x: number; y: number } | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  const getSvgPoint = useCallback(
    (e: React.MouseEvent): { x: number; y: number } | null => {
      const svg = svgRef.current;
      if (!svg) return null;
      const rect = svg.getBoundingClientRect();
      return {
        x: e.clientX - rect.left - margin.left,
        y: e.clientY - rect.top - margin.top,
      };
    },
    [margin.left, margin.top],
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
    if (interactionMode !== "select" || !rectStart || !rectEnd) {
      setRectStart(null);
      setRectEnd(null);
      return;
    }

    const x1 = xScale.invert(Math.min(rectStart.x, rectEnd.x));
    const x2 = xScale.invert(Math.max(rectStart.x, rectEnd.x));
    const y1 = yScale.invert(Math.min(rectStart.y, rectEnd.y));
    const y2 = yScale.invert(Math.max(rectStart.y, rectEnd.y));

    onSelect({
      x1: Math.min(x1, x2),
      x2: Math.max(x1, x2),
      y1: Math.min(y1, y2),
      y2: Math.max(y1, y2),
    });

    setRectStart(null);
    setRectEnd(null);
  }, [interactionMode, rectStart, rectEnd, xScale, yScale, onSelect]);

  const selectionRect = useMemo(() => {
    if (!rectStart || !rectEnd) return null;
    return {
      x: Math.min(rectStart.x, rectEnd.x),
      y: Math.min(rectStart.y, rectEnd.y),
      width: Math.abs(rectEnd.x - rectStart.x),
      height: Math.abs(rectEnd.y - rectStart.y),
    };
  }, [rectStart, rectEnd]);

  return {
    svgRef,
    selectionRect,
    handleMouseDown,
    handleMouseMove,
    handleMouseUp,
    isSelecting: interactionMode === "select",
  };
}
