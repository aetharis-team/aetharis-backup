import { useMemo, useCallback, useState, useRef } from "react";
import { scaleLinear } from "@visx/scale";
import { Group } from "@visx/group";
import { AxisBottom, AxisLeft } from "@visx/axis";
import { Text } from "@visx/text";
import { Zoom } from "@visx/zoom";
import { useTooltip, TooltipWithBounds } from "@visx/tooltip";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import { useCosmicSelectionStore, useIsSelectionActive } from "../store/selectionStore";
import type { HRDataPoint, HRReferenceData, InteractionMode } from "../types";

interface HRDiagramProps {
  queryPoints: HRDataPoint[];
  referenceData: HRReferenceData;
  interactionMode?: InteractionMode;
  onPointClick?: (id: string) => void;
  onRectangleSelect?: (ids: string[]) => void;
}

const MARGIN = { top: 20, right: 20, bottom: 50, left: 60 };
const WIDTH = 700;
const HEIGHT = 500;
const INNER_W = WIDTH - MARGIN.left - MARGIN.right;
const INNER_H = HEIGHT - MARGIN.top - MARGIN.bottom;

// Spectral type color gradient (OBAFGKM: blue -> white -> yellow -> orange -> red)
function spectralColor(bpRp: number): string {
  if (bpRp < 0) return "#9bb0ff";       // O/B - blue
  if (bpRp < 0.3) return "#aabfff";     // A - blue-white
  if (bpRp < 0.6) return "#cad7ff";     // F - white
  if (bpRp < 0.8) return "#f8f7ff";     // G - yellow-white
  if (bpRp < 1.0) return "#fff4ea";     // K early - light yellow
  if (bpRp < 1.4) return "#ffd2a1";     // K late - orange
  return "#ffaa6f";                       // M - red-orange
}

// Point size scaled by magnitude (brighter = larger)
function pointRadius(absMag: number): number {
  return Math.max(2, Math.min(6, 8 - absMag * 0.4));
}

export default function HRDiagram({ queryPoints, referenceData, interactionMode = "pan", onPointClick, onRectangleSelect }: HRDiagramProps) {
  const { t } = useTranslation("modules");
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);
  const { tooltipData, tooltipLeft, tooltipTop, tooltipOpen, showTooltip, hideTooltip } =
    useTooltip<HRDataPoint>();

  // Selection state from store
  const selectedSourceIds = useCosmicSelectionStore((s) => s.selectedSourceIds);
  const focusedSourceId = useCosmicSelectionStore((s) => s.focusedSourceId);
  const isSelectionActive = useIsSelectionActive();

  // Rectangle selection state
  const [rectStart, setRectStart] = useState<{ x: number; y: number } | null>(null);
  const [rectEnd, setRectEnd] = useState<{ x: number; y: number } | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  const xScale = useMemo(
    () =>
      scaleLinear<number>({
        domain: referenceData.xRange,
        range: [0, INNER_W],
      }),
    [referenceData.xRange],
  );

  const yScale = useMemo(
    () =>
      scaleLinear<number>({
        domain: referenceData.yRange,
        range: [0, INNER_H], // Inverted: small mag (bright) at top
      }),
    [referenceData.yRange],
  );

  // Pre-compute heatmap rects
  const heatmapRects = useMemo(() => {
    const { grid } = referenceData;
    const rows = grid.length;
    const cols = grid[0]?.length ?? 0;
    if (rows === 0 || cols === 0) return [];

    const cellW = INNER_W / rows;
    const cellH = INNER_H / cols;
    const rects: { x: number; y: number; w: number; h: number; opacity: number }[] = [];

    for (let i = 0; i < rows; i++) {
      for (let j = 0; j < cols; j++) {
        const val: number | undefined = grid[i]?.[j];
        if (val === undefined || val <= 0.01) continue; // Skip near-empty cells
        const xFrac = i / rows;
        const yFrac = j / cols;
        rects.push({
          x: xFrac * INNER_W,
          y: yFrac * INNER_H,
          w: cellW + 0.5, // Slight overlap to avoid gaps
          h: cellH + 0.5,
          opacity: Math.pow(val, 0.4), // Gamma correction for visual spread
        });
      }
    }
    return rects;
  }, [referenceData]);

  const handlePointHover = useCallback(
    (point: HRDataPoint, idx: number, event: React.MouseEvent) => {
      setHoveredIdx(idx);
      showTooltip({
        tooltipData: point,
        tooltipLeft: event.clientX,
        tooltipTop: event.clientY,
      });
    },
    [showTooltip],
  );

  const handlePointLeave = useCallback(() => {
    setHoveredIdx(null);
    hideTooltip();
  }, [hideTooltip]);

  // Annotation positions (approximate regions in B-V / Abs Mag space)
  const annotations = useMemo(
    () => [
      { label: t("cosmicQueries.diagram.mainSequence"), bpRp: 0.8, absMag: 5.5 },
      { label: t("cosmicQueries.diagram.redGiants"), bpRp: 1.3, absMag: 0.5 },
      { label: t("cosmicQueries.diagram.whiteDwarfs"), bpRp: 0.2, absMag: 8.5 },
    ],
    [t],
  );

  // Rectangle selection handlers
  const getSvgPoint = useCallback((e: React.MouseEvent): { x: number; y: number } | null => {
    const svg = svgRef.current;
    if (!svg) return null;
    const rect = svg.getBoundingClientRect();
    return {
      x: e.clientX - rect.left - MARGIN.left,
      y: e.clientY - rect.top - MARGIN.top,
    };
  }, []);

  const handleSelectMouseDown = useCallback(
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

  const handleSelectMouseMove = useCallback(
    (e: React.MouseEvent) => {
      if (interactionMode !== "select" || !rectStart) return;
      const pt = getSvgPoint(e);
      if (pt) setRectEnd(pt);
    },
    [interactionMode, rectStart, getSvgPoint],
  );

  const handleSelectMouseUp = useCallback(() => {
    if (interactionMode !== "select" || !rectStart || !rectEnd || !onRectangleSelect) {
      setRectStart(null);
      setRectEnd(null);
      return;
    }

    const x1 = Math.min(rectStart.x, rectEnd.x);
    const x2 = Math.max(rectStart.x, rectEnd.x);
    const y1 = Math.min(rectStart.y, rectEnd.y);
    const y2 = Math.max(rectStart.y, rectEnd.y);

    // Convert pixel rect to data coords
    const dataX1 = xScale.invert(x1);
    const dataX2 = xScale.invert(x2);
    const dataY1 = yScale.invert(y1);
    const dataY2 = yScale.invert(y2);

    const minX = Math.min(dataX1, dataX2);
    const maxX = Math.max(dataX1, dataX2);
    const minY = Math.min(dataY1, dataY2);
    const maxY = Math.max(dataY1, dataY2);

    const matchedIds: string[] = [];
    for (const p of queryPoints) {
      if (p.source_id && p.bp_rp >= minX && p.bp_rp <= maxX && p.abs_mag >= minY && p.abs_mag <= maxY) {
        matchedIds.push(p.source_id);
      }
    }

    if (matchedIds.length > 0) {
      onRectangleSelect(matchedIds);
    }

    setRectStart(null);
    setRectEnd(null);
  }, [interactionMode, rectStart, rectEnd, xScale, yScale, queryPoints, onRectangleSelect]);

  // Selection rectangle dimensions
  const selectionRect = useMemo(() => {
    if (!rectStart || !rectEnd) return null;
    return {
      x: Math.min(rectStart.x, rectEnd.x),
      y: Math.min(rectStart.y, rectEnd.y),
      width: Math.abs(rectEnd.x - rectStart.x),
      height: Math.abs(rectEnd.y - rectStart.y),
    };
  }, [rectStart, rectEnd]);

  return (
    <div id="hr-diagram-capture-target">
      <Zoom<SVGSVGElement>
        width={WIDTH}
        height={HEIGHT}
        scaleXMin={0.5}
        scaleXMax={10}
        scaleYMin={0.5}
        scaleYMax={10}
      >
        {(zoom) => (
          <div className="relative">
            <svg
              ref={(node) => {
                if (interactionMode === "pan" && node) {
                  // Let visx/zoom handle ref in pan mode
                  (zoom.containerRef as React.MutableRefObject<SVGSVGElement | null>).current = node;
                }
                (svgRef as React.MutableRefObject<SVGSVGElement | null>).current = node;
              }}
              width={WIDTH}
              height={HEIGHT}
              className="touch-none"
              style={{ cursor: interactionMode === "select" ? "crosshair" : zoom.isDragging ? "grabbing" : "grab" }}
              onMouseDown={interactionMode === "select" ? handleSelectMouseDown : undefined}
              onMouseMove={interactionMode === "select" ? handleSelectMouseMove : undefined}
              onMouseUp={interactionMode === "select" ? handleSelectMouseUp : undefined}
            >
              <rect width={WIDTH} height={HEIGHT} fill="#0a0a0f" rx={4} />
              <Group left={MARGIN.left} top={MARGIN.top} transform={zoom.toString()}>
                {/* Heatmap background */}
                {heatmapRects.map((r, i) => (
                  <rect
                    key={i}
                    x={r.x}
                    y={r.y}
                    width={r.w}
                    height={r.h}
                    fill="#4a9eff"
                    opacity={r.opacity * 0.6}
                  />
                ))}

                {/* Query points */}
                {queryPoints.map((p, i) => {
                  const cx = xScale(p.bp_rp);
                  const cy = yScale(p.abs_mag);
                  if (cx < 0 || cx > INNER_W || cy < 0 || cy > INNER_H) return null;

                  const isSelected = p.source_id ? p.source_id in selectedSourceIds : false;
                  const isFocused = p.source_id === focusedSourceId;
                  const isDimmed = isSelectionActive && !isSelected;

                  let fill = spectralColor(p.bp_rp);
                  let opacity = 0.85;
                  let stroke = "none";
                  let strokeWidth = 1;

                  if (isSelected) {
                    fill = "#ffd700";
                    opacity = 1;
                  } else if (isDimmed) {
                    opacity = 0.15;
                  }

                  if (isFocused) {
                    stroke = "#fff";
                    strokeWidth = 2;
                  } else if (hoveredIdx === i) {
                    stroke = "#fff";
                    strokeWidth = 1;
                  }

                  return (
                    <circle
                      key={p.source_id ?? i}
                      cx={cx}
                      cy={cy}
                      r={hoveredIdx === i || isFocused ? pointRadius(p.abs_mag) + 2 : pointRadius(p.abs_mag)}
                      fill={fill}
                      opacity={opacity}
                      stroke={stroke}
                      strokeWidth={strokeWidth}
                      style={{ cursor: "pointer" }}
                      onMouseEnter={(e) => handlePointHover(p, i, e)}
                      onMouseLeave={handlePointLeave}
                      onClick={() => p.source_id && onPointClick?.(p.source_id)}
                    />
                  );
                })}

                {/* Selection rectangle overlay */}
                {selectionRect && (
                  <rect
                    x={selectionRect.x}
                    y={selectionRect.y}
                    width={selectionRect.width}
                    height={selectionRect.height}
                    fill="#ffd700"
                    fillOpacity={0.1}
                    stroke="#ffd700"
                    strokeWidth={1.5}
                    strokeDasharray="5,3"
                    pointerEvents="none"
                  />
                )}

                {/* Annotations */}
                {annotations.map((a) => {
                  const x = xScale(a.bpRp);
                  const y = yScale(a.absMag);
                  if (x < 0 || x > INNER_W || y < 0 || y > INNER_H) return null;
                  return (
                    <Text
                      key={a.label}
                      x={x}
                      y={y}
                      fill="#666"
                      fontSize={11}
                      fontStyle="italic"
                      textAnchor="middle"
                    >
                      {a.label}
                    </Text>
                  );
                })}
              </Group>

              {/* Axes (outside zoom transform) */}
              <Group left={MARGIN.left} top={MARGIN.top}>
                <AxisBottom
                  scale={xScale}
                  top={INNER_H}
                  stroke="#444"
                  tickStroke="#444"
                  tickLabelProps={{ fill: "#999", fontSize: 10, textAnchor: "middle" }}
                  label={t("cosmicQueries.diagram.xAxis")}
                  labelProps={{ fill: "#999", fontSize: 12, textAnchor: "middle" }}
                  labelOffset={15}
                />
                <AxisLeft
                  scale={yScale}
                  stroke="#444"
                  tickStroke="#444"
                  tickLabelProps={{ fill: "#999", fontSize: 10, textAnchor: "end" }}
                  label={t("cosmicQueries.diagram.yAxis")}
                  labelProps={{ fill: "#999", fontSize: 12, textAnchor: "middle" }}
                  labelOffset={40}
                />
              </Group>
            </svg>

            {/* Reset zoom button */}
            <div className="absolute right-2 top-2">
              <Button size="sm" onClick={() => zoom.reset()}>
                {t("cosmicQueries.diagram.resetZoom")}
              </Button>
            </div>
          </div>
        )}
      </Zoom>

      {/* Tooltip */}
      {tooltipOpen && tooltipData && (
        <TooltipWithBounds left={tooltipLeft} top={tooltipTop} className="!bg-obsidian !border-graphite !text-text-primary !text-xs">
          <div className="space-y-0.5">
            {tooltipData.source_id && <div>ID: {tooltipData.source_id}</div>}
            <div>BP-RP: {tooltipData.bp_rp.toFixed(3)}</div>
            <div>Abs Mag: {tooltipData.abs_mag.toFixed(2)}</div>
            {tooltipData.spectral_type && <div>Type: {tooltipData.spectral_type}</div>}
          </div>
        </TooltipWithBounds>
      )}
    </div>
  );
}
