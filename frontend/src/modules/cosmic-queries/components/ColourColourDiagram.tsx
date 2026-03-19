import { useMemo, useCallback, useState } from "react";
import { scaleLinear } from "@visx/scale";
import { Group } from "@visx/group";
import { AxisBottom, AxisLeft } from "@visx/axis";
import { Zoom } from "@visx/zoom";
import { TooltipWithBounds } from "@visx/tooltip";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import { useCosmicSelectionStore, useIsSelectionActive } from "../store/selectionStore";
import { useScatterTooltip } from "../hooks/useScatterTooltip";
import { colourIndex } from "../utils/astronomyUtils";
import type { InteractionMode, ScatterDataPoint } from "../types";

interface ColourColourPreset {
  id: string;
  labelKey: string;
  xBand1: string;
  xBand2: string;
  yBand1: string;
  yBand2: string;
  xLabel: string;
  yLabel: string;
}

const PRESETS: ColourColourPreset[] = [
  { id: "2mass", labelKey: "cosmicQueries.presets.2mass", xBand1: "j_mag", xBand2: "h_mag", yBand1: "h_mag", yBand2: "k_mag", xLabel: "J - H", yLabel: "H - K" },
  { id: "gaia2mass", labelKey: "cosmicQueries.presets.gaia2mass", xBand1: "phot_bp_mean_mag", xBand2: "phot_rp_mean_mag", yBand1: "phot_g_mean_mag", yBand2: "k_mag", xLabel: "BP - RP", yLabel: "G - K" },
  { id: "sdss", labelKey: "cosmicQueries.presets.sdss", xBand1: "sdss_u", xBand2: "sdss_g", yBand1: "sdss_g", yBand2: "sdss_r", xLabel: "u - g", yLabel: "g - r" },
];

interface ColourColourDiagramProps {
  data: Record<string, unknown>[];
  interactionMode: InteractionMode;
  onRectangleSelect?: (ids: string[]) => void;
}

const MARGIN = { top: 20, right: 20, bottom: 50, left: 60 };
const WIDTH = 650;
const HEIGHT = 500;
const INNER_W = WIDTH - MARGIN.left - MARGIN.right;
const INNER_H = HEIGHT - MARGIN.top - MARGIN.bottom;
const SOURCE_ID_KEYS = ["source_id", "SOURCE_ID", "DESIGNATION", "designation"];

function findSourceId(row: Record<string, unknown>): string | null {
  for (const key of SOURCE_ID_KEYS) {
    if (row[key] != null) return String(row[key]);
  }
  return null;
}

export default function ColourColourDiagram({ data, interactionMode, onRectangleSelect }: ColourColourDiagramProps) {
  const { t } = useTranslation("modules");
  const [activePreset, setActivePreset] = useState<string>("2mass");
  const selectedSourceIds = useCosmicSelectionStore((s) => s.selectedSourceIds);
  const focusedSourceId = useCosmicSelectionStore((s) => s.focusedSourceId);
  const focusSource = useCosmicSelectionStore((s) => s.focusSource);
  const isSelectionActive = useIsSelectionActive();
  const { tooltipData, tooltipLeft, tooltipTop, tooltipOpen, hoveredIdx, handleHover, handleLeave } = useScatterTooltip();

  // Rectangle selection state
  const [rectStart, setRectStart] = useState<{ x: number; y: number } | null>(null);
  const [rectEnd, setRectEnd] = useState<{ x: number; y: number } | null>(null);

  const preset = PRESETS.find((p) => p.id === activePreset) ?? PRESETS[0]!;

  // Available presets (only show if required bands exist in data)
  const availablePresets = useMemo(() => {
    if (data.length === 0) return [];
    const first = data[0];
    if (!first) return [];
    const keys = new Set(Object.keys(first));
    return PRESETS.filter(
      (p) => keys.has(p.xBand1) && keys.has(p.xBand2) && keys.has(p.yBand1) && keys.has(p.yBand2),
    );
  }, [data]);

  // Compute scatter points
  const points = useMemo((): ScatterDataPoint[] => {
    const result: ScatterDataPoint[] = [];
    for (const row of data) {
      const xVal = colourIndex(row[preset.xBand1], row[preset.xBand2]);
      const yVal = colourIndex(row[preset.yBand1], row[preset.yBand2]);
      if (xVal == null || yVal == null) continue;
      const sourceId = findSourceId(row);
      if (!sourceId) continue;
      result.push({ source_id: sourceId, x: xVal, y: yVal, ...row });
    }
    return result;
  }, [data, preset]);

  // Scales
  const xScale = useMemo(() => {
    if (points.length === 0) return scaleLinear<number>({ domain: [0, 1], range: [0, INNER_W] });
    const xs = points.map((p) => p.x);
    const pad = 0.1;
    return scaleLinear<number>({ domain: [Math.min(...xs) - pad, Math.max(...xs) + pad], range: [0, INNER_W] });
  }, [points]);

  const yScale = useMemo(() => {
    if (points.length === 0) return scaleLinear<number>({ domain: [0, 1], range: [0, INNER_H] });
    const ys = points.map((p) => p.y);
    const pad = 0.1;
    return scaleLinear<number>({ domain: [Math.min(...ys) - pad, Math.max(...ys) + pad], range: [0, INNER_H] });
  }, [points]);

  // Selection rect helpers
  const getSvgPoint = useCallback((e: React.MouseEvent, svg: SVGSVGElement) => {
    const rect = svg.getBoundingClientRect();
    return { x: e.clientX - rect.left - MARGIN.left, y: e.clientY - rect.top - MARGIN.top };
  }, []);

  const handleSelectMouseDown = useCallback((e: React.MouseEvent<SVGSVGElement>) => {
    if (interactionMode !== "select") return;
    const pt = getSvgPoint(e, e.currentTarget);
    setRectStart(pt);
    setRectEnd(pt);
  }, [interactionMode, getSvgPoint]);

  const handleSelectMouseMove = useCallback((e: React.MouseEvent<SVGSVGElement>) => {
    if (interactionMode !== "select" || !rectStart) return;
    const pt = getSvgPoint(e, e.currentTarget);
    setRectEnd(pt);
  }, [interactionMode, rectStart, getSvgPoint]);

  const handleSelectMouseUp = useCallback(() => {
    if (interactionMode !== "select" || !rectStart || !rectEnd || !onRectangleSelect) {
      setRectStart(null);
      setRectEnd(null);
      return;
    }
    const x1 = xScale.invert(Math.min(rectStart.x, rectEnd.x));
    const x2 = xScale.invert(Math.max(rectStart.x, rectEnd.x));
    const y1 = yScale.invert(Math.min(rectStart.y, rectEnd.y));
    const y2 = yScale.invert(Math.max(rectStart.y, rectEnd.y));
    const minX = Math.min(x1, x2), maxX = Math.max(x1, x2);
    const minY = Math.min(y1, y2), maxY = Math.max(y1, y2);
    const ids = points.filter((p) => p.x >= minX && p.x <= maxX && p.y >= minY && p.y <= maxY).map((p) => p.source_id);
    if (ids.length > 0) onRectangleSelect(ids);
    setRectStart(null);
    setRectEnd(null);
  }, [interactionMode, rectStart, rectEnd, xScale, yScale, points, onRectangleSelect]);

  const selectionRect = useMemo(() => {
    if (!rectStart || !rectEnd) return null;
    return { x: Math.min(rectStart.x, rectEnd.x), y: Math.min(rectStart.y, rectEnd.y), width: Math.abs(rectEnd.x - rectStart.x), height: Math.abs(rectEnd.y - rectStart.y) };
  }, [rectStart, rectEnd]);

  if (availablePresets.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-16 text-text-secondary">
        <p>{t("cosmicQueries.errors.missingBands", { x: "J/H/K", y: "u/g/r" })}</p>
      </div>
    );
  }

  if (points.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-16 text-text-secondary">
        <p>{t("cosmicQueries.diagram.insufficientData")}</p>
      </div>
    );
  }

  return (
    <div>
      {/* Preset selector */}
      <div className="mb-2 flex items-center gap-2">
        <span className="text-xs text-text-secondary">Preset:</span>
        {availablePresets.map((p) => (
          <button
            key={p.id}
            onClick={() => setActivePreset(p.id)}
            className={`rounded px-2 py-0.5 text-xs ${activePreset === p.id ? "bg-stellar text-white" : "text-text-tertiary hover:text-text-secondary"}`}
          >
            {t(p.labelKey)}
          </button>
        ))}
      </div>

      <Zoom<SVGSVGElement> width={WIDTH} height={HEIGHT} scaleXMin={0.5} scaleXMax={10} scaleYMin={0.5} scaleYMax={10}>
        {(zoom) => (
          <div className="relative">
            <svg
              ref={(node) => {
                if (interactionMode === "pan" && node) {
                  (zoom.containerRef as React.MutableRefObject<SVGSVGElement | null>).current = node;
                }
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
                {points.map((p, i) => {
                  const cx = xScale(p.x);
                  const cy = yScale(p.y);
                  if (cx < 0 || cx > INNER_W || cy < 0 || cy > INNER_H) return null;

                  const isSelected = p.source_id in selectedSourceIds;
                  const isFocused = p.source_id === focusedSourceId;
                  const isDimmed = isSelectionActive && !isSelected;

                  return (
                    <circle
                      key={p.source_id}
                      cx={cx}
                      cy={cy}
                      r={hoveredIdx === i || isFocused ? 5 : 3}
                      fill={isSelected ? "#ffd700" : "#3fb950"}
                      opacity={isDimmed ? 0.15 : 0.85}
                      stroke={isFocused ? "#fff" : hoveredIdx === i ? "#fff" : "none"}
                      strokeWidth={isFocused ? 2 : 1}
                      style={{ cursor: "pointer" }}
                      onMouseEnter={(e) => handleHover({ source_id: p.source_id, x: p.x, y: p.y, xLabel: preset.xLabel, yLabel: preset.yLabel }, i, e)}
                      onMouseLeave={handleLeave}
                      onClick={() => focusSource(p.source_id)}
                    />
                  );
                })}

                {selectionRect && (
                  <rect x={selectionRect.x} y={selectionRect.y} width={selectionRect.width} height={selectionRect.height} fill="#ffd700" fillOpacity={0.1} stroke="#ffd700" strokeWidth={1.5} strokeDasharray="5,3" pointerEvents="none" />
                )}
              </Group>

              <Group left={MARGIN.left} top={MARGIN.top}>
                <AxisBottom scale={xScale} top={INNER_H} stroke="#444" tickStroke="#444" tickLabelProps={{ fill: "#999", fontSize: 10, textAnchor: "middle" }} label={preset.xLabel} labelProps={{ fill: "#999", fontSize: 12, textAnchor: "middle" }} labelOffset={15} />
                <AxisLeft scale={yScale} stroke="#444" tickStroke="#444" tickLabelProps={{ fill: "#999", fontSize: 10, textAnchor: "end" }} label={preset.yLabel} labelProps={{ fill: "#999", fontSize: 12, textAnchor: "middle" }} labelOffset={40} />
              </Group>
            </svg>
            <div className="absolute right-2 top-2">
              <Button size="sm" onClick={() => zoom.reset()}>{t("cosmicQueries.diagram.resetZoom")}</Button>
            </div>
          </div>
        )}
      </Zoom>

      {tooltipOpen && tooltipData && (
        <TooltipWithBounds left={tooltipLeft} top={tooltipTop} className="!bg-obsidian !border-graphite !text-text-primary !text-xs">
          <div className="space-y-0.5">
            {tooltipData.source_id && <div>ID: {tooltipData.source_id}</div>}
            <div>{tooltipData.xLabel}: {tooltipData.x.toFixed(3)}</div>
            <div>{tooltipData.yLabel}: {tooltipData.y.toFixed(3)}</div>
          </div>
        </TooltipWithBounds>
      )}
    </div>
  );
}
