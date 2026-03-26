import { useMemo, useCallback } from "react";
import { scaleLog } from "@visx/scale";
import { Group } from "@visx/group";
import { AxisBottom, AxisLeft } from "@visx/axis";
import { LinePath } from "@visx/shape";
import { TooltipWithBounds } from "@visx/tooltip";
import { useTranslation } from "react-i18next";
import { LoadingSpinner, QueryErrorAlert } from "@/shared/components";
import { useCosmicSelectionStore } from "../store/selectionStore";
import { useScatterTooltip } from "../hooks/useScatterTooltip";
import { magToFlux, type SEDPoint } from "../utils/astronomyUtils";
import { findSourceId } from "../utils/sourceUtils";
import { extractSourceMagnitudes } from "../utils/dataTransformUtils";
import { BAND_COLORS, createChartDimensions } from "../utils/chartConstants";
import { useSED } from "../hooks";
import type { SEDResponse } from "@/api/types";
import type { CatalogRow } from "../types";

interface SEDChartProps {
  data: CatalogRow[];
}

const { margin: MARGIN, width: WIDTH, height: HEIGHT, innerW: INNER_W, innerH: INNER_H } = createChartDimensions({ margin: { left: 70 }, height: 450 });

const MAG_PATTERN = /^(phot_[a-z]+_mean_mag|[a-z]_mag|sdss_[a-z]|w[1-4]_mag|fuv_mag|nuv_mag|apass_[bv]|hip_vmag)$/;

export default function SEDChart({ data }: SEDChartProps) {
  const { t } = useTranslation("modules");
  const focusedSourceId = useCosmicSelectionStore((s) => s.focusedSourceId);
  const { tooltipData, tooltipLeft, tooltipTop, tooltipOpen, hoveredIdx, handleHover, handleLeave } = useScatterTooltip();

  const sedMutation = useSED();

  // Find the focused source row
  const sourceRow = useMemo(() => {
    if (!focusedSourceId) return null;
    return data.find((row) => findSourceId(row) === focusedSourceId) ?? null;
  }, [data, focusedSourceId]);

  // Extract magnitudes from focused source
  const sourceMagnitudes = useMemo(() => {
    if (!sourceRow) return [];
    return extractSourceMagnitudes(sourceRow, MAG_PATTERN);
  }, [sourceRow]);

  // Client-side SED computation (fallback if no backend)
  const clientSedPoints = useMemo((): SEDPoint[] => {
    const pts: SEDPoint[] = [];
    for (const m of sourceMagnitudes) {
      const pt = magToFlux(m.band, m.value, m.error);
      if (pt) pts.push(pt);
    }
    return pts.sort((a, b) => a.wavelength_um - b.wavelength_um);
  }, [sourceMagnitudes]);

  // Fetch from backend for blackbody
  const fetchSED = useCallback(() => {
    if (sourceMagnitudes.length === 0) return;
    const teff = sourceRow?.teff_gspphot;
    sedMutation.mutate({
      magnitudes: sourceMagnitudes,
      teff: typeof teff === "number" && isFinite(teff) ? teff : undefined,
    });
  }, [sourceMagnitudes, sourceRow, sedMutation]);

  // Use backend data if available, else client-side
  const sedData: SEDResponse | undefined = sedMutation.data;
  const displayPoints = useMemo(() => {
    if (sedData) {
      return sedData.wavelengths_um.map((wl: number, i: number) => ({
        wavelength_um: wl,
        flux_jy: sedData.fluxes_jy[i]!,
        error_jy: sedData.errors_jy[i] ?? null,
        band: sedData.bands[i]!,
      }));
    }
    return clientSedPoints;
  }, [sedData, clientSedPoints]);

  const blackbody = useMemo(() => {
    if (!sedData?.blackbody_wavelengths_um || !sedData?.blackbody_fluxes_jy) return null;
    return sedData.blackbody_wavelengths_um.map((wl: number, i: number) => ({
      x: wl,
      y: sedData.blackbody_fluxes_jy![i]!,
    }));
  }, [sedData]);

  // Scales (log-log)
  const xScale = useMemo(() => {
    if (displayPoints.length === 0) return scaleLog<number>({ domain: [0.1, 30], range: [0, INNER_W], base: 10 });
    const wls = displayPoints.map((p) => p.wavelength_um);
    return scaleLog<number>({ domain: [Math.min(...wls) * 0.5, Math.max(...wls) * 2], range: [0, INNER_W], base: 10 });
  }, [displayPoints]);

  const yScale = useMemo(() => {
    if (displayPoints.length === 0) return scaleLog<number>({ domain: [0.01, 10000], range: [INNER_H, 0], base: 10 });
    const fls = displayPoints.map((p) => p.flux_jy).filter((f) => f > 0);
    if (fls.length === 0) return scaleLog<number>({ domain: [0.01, 10000], range: [INNER_H, 0], base: 10 });
    return scaleLog<number>({ domain: [Math.min(...fls) * 0.3, Math.max(...fls) * 3], range: [INNER_H, 0], base: 10 });
  }, [displayPoints]);

  if (!focusedSourceId) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-16 text-text-secondary">
        <p>{t("cosmicQueries.sed.clickToView")}</p>
      </div>
    );
  }

  if (sourceMagnitudes.length < 2) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-16 text-text-secondary">
        <p>{t("cosmicQueries.errors.needsCrossmatch")}</p>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-2 flex items-center gap-2">
        <span className="text-xs text-text-secondary">SED: {focusedSourceId}</span>
        <button
          onClick={fetchSED}
          disabled={sedMutation.isPending}
          className="rounded border border-graphite px-2 py-0.5 text-xs text-text-primary hover:bg-slate disabled:opacity-50"
        >
          {sedMutation.isPending ? <LoadingSpinner size="sm" /> : t("cosmicQueries.sed.fetchBlackbody")}
        </button>
        {sedMutation.isError && <QueryErrorAlert>{String(sedMutation.error)}</QueryErrorAlert>}
      </div>

      <svg width={WIDTH} height={HEIGHT}>
        <rect width={WIDTH} height={HEIGHT} fill="#0a0a0f" rx={4} />
        <Group left={MARGIN.left} top={MARGIN.top}>
          {/* Blackbody curve */}
          {blackbody && (
            <LinePath
              data={blackbody}
              x={(d) => xScale(d.x)}
              y={(d) => yScale(d.y)}
              stroke="#ff6b6b"
              strokeWidth={1.5}
              strokeDasharray="4,2"
              strokeOpacity={0.7}
            />
          )}

          {/* Data points with error bars */}
          {displayPoints.map((p, i) => {
            const cx = xScale(p.wavelength_um);
            const cy = yScale(p.flux_jy);
            if (cx < 0 || cx > INNER_W || cy < 0 || cy > INNER_H) return null;

            return (
              <g key={p.band}>
                {/* Error bar */}
                {p.error_jy != null && (
                  <line
                    x1={cx}
                    x2={cx}
                    y1={yScale(Math.max(0.001, p.flux_jy - p.error_jy))}
                    y2={yScale(p.flux_jy + p.error_jy)}
                    stroke={BAND_COLORS[p.band] ?? "#888"}
                    strokeWidth={1}
                    opacity={0.6}
                  />
                )}
                {/* Point */}
                <circle
                  cx={cx}
                  cy={cy}
                  r={hoveredIdx === i ? 6 : 4}
                  fill={BAND_COLORS[p.band] ?? "#888"}
                  stroke={hoveredIdx === i ? "#fff" : "none"}
                  strokeWidth={1}
                  style={{ cursor: "pointer" }}
                  onMouseEnter={(e) =>
                    handleHover(
                      { source_id: p.band, x: p.wavelength_um, y: p.flux_jy, xLabel: "wavelength (um)", yLabel: "flux (Jy)" },
                      i,
                      e,
                    )
                  }
                  onMouseLeave={handleLeave}
                />
              </g>
            );
          })}

          {/* Axes */}
          <AxisBottom
            scale={xScale}
            top={INNER_H}
            stroke="#444"
            tickStroke="#444"
            tickLabelProps={{ fill: "#999", fontSize: 10, textAnchor: "middle" }}
            label="Wavelength (um)"
            labelProps={{ fill: "#999", fontSize: 12, textAnchor: "middle" }}
            labelOffset={15}
            numTicks={6}
          />
          <AxisLeft
            scale={yScale}
            stroke="#444"
            tickStroke="#444"
            tickLabelProps={{ fill: "#999", fontSize: 10, textAnchor: "end" }}
            label="Flux (Jy)"
            labelProps={{ fill: "#999", fontSize: 12, textAnchor: "middle" }}
            labelOffset={50}
            numTicks={6}
          />
        </Group>
      </svg>

      {tooltipOpen && tooltipData && (
        <TooltipWithBounds left={tooltipLeft} top={tooltipTop} className="!bg-obsidian !border-graphite !text-text-primary !text-xs">
          <div className="space-y-0.5">
            <div>Band: {tooltipData.source_id}</div>
            <div>Wavelength: {tooltipData.x.toFixed(3)} um</div>
            <div>Flux: {tooltipData.y.toFixed(4)} Jy</div>
          </div>
        </TooltipWithBounds>
      )}
    </div>
  );
}
