import { useMemo, useState, useCallback } from "react";
import { scaleLog } from "@visx/scale";
import { Group } from "@visx/group";
import { AxisBottom, AxisLeft } from "@visx/axis";
import { LinePath } from "@visx/shape";
import { TooltipWithBounds } from "@visx/tooltip";
import { useTranslation } from "react-i18next";
import { LoadingSpinner } from "@/shared/components";
import { useCosmicSelectionStore } from "../store/selectionStore";
import { useScatterTooltip } from "../hooks/useScatterTooltip";
import { magToFlux, type SEDPoint } from "../utils/astronomyUtils";
import { apiClient } from "@/api/client";

interface SEDChartProps {
  data: Record<string, unknown>[];
}

const MARGIN = { top: 20, right: 20, bottom: 50, left: 70 };
const WIDTH = 650;
const HEIGHT = 450;
const INNER_W = WIDTH - MARGIN.left - MARGIN.right;
const INNER_H = HEIGHT - MARGIN.top - MARGIN.bottom;

const SOURCE_ID_KEYS = ["source_id", "SOURCE_ID", "DESIGNATION", "designation"];
const MAG_PATTERN = /^(phot_[a-z]+_mean_mag|[a-z]_mag|sdss_[a-z]|w[1-4]_mag|fuv_mag|nuv_mag|apass_[bv]|hip_vmag)$/;

// Color by catalog family
const BAND_COLORS: Record<string, string> = {
  phot_g_mean_mag: "#4a9eff",
  phot_bp_mean_mag: "#4a9eff",
  phot_rp_mean_mag: "#4a9eff",
  j_mag: "#3fb950",
  h_mag: "#3fb950",
  k_mag: "#3fb950",
  sdss_u: "#f0883e",
  sdss_g: "#f0883e",
  sdss_r: "#f0883e",
  sdss_i: "#f0883e",
  sdss_z: "#f0883e",
  w1_mag: "#f85149",
  w2_mag: "#f85149",
  w3_mag: "#f85149",
  w4_mag: "#f85149",
  fuv_mag: "#a371f7",
  nuv_mag: "#a371f7",
  apass_b: "#d2a8ff",
  apass_v: "#d2a8ff",
  hip_vmag: "#d2a8ff",
};

function findSourceId(row: Record<string, unknown>): string | null {
  for (const key of SOURCE_ID_KEYS) {
    if (row[key] != null) return String(row[key]);
  }
  return null;
}

interface SEDApiResponse {
  wavelengths_um: number[];
  fluxes_jy: number[];
  errors_jy: (number | null)[];
  bands: string[];
  blackbody_wavelengths_um?: number[];
  blackbody_fluxes_jy?: number[];
}

export default function SEDChart({ data }: SEDChartProps) {
  const { t } = useTranslation("modules");
  const focusedSourceId = useCosmicSelectionStore((s) => s.focusedSourceId);
  const { tooltipData, tooltipLeft, tooltipTop, tooltipOpen, hoveredIdx, handleHover, handleLeave } = useScatterTooltip();

  const [sedData, setSedData] = useState<SEDApiResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Find the focused source row
  const sourceRow = useMemo(() => {
    if (!focusedSourceId) return null;
    return data.find((row) => findSourceId(row) === focusedSourceId) ?? null;
  }, [data, focusedSourceId]);

  // Extract magnitudes from focused source
  const sourceMagnitudes = useMemo(() => {
    if (!sourceRow) return [];
    const mags: { band: string; value: number; error: number | null }[] = [];
    for (const [key, val] of Object.entries(sourceRow)) {
      if (!MAG_PATTERN.test(key)) continue;
      if (typeof val !== "number" || !isFinite(val)) continue;
      const errKey = key.replace(/_mag$/, "_mag_err").replace(/^phot_/, "phot_").replace(/_mean_mag/, "_mean_mag");
      // Try common error key patterns
      const errVal = sourceRow[`${key}_err`] ?? sourceRow[`e_${key}`] ?? sourceRow[errKey];
      const errorNum = typeof errVal === "number" && isFinite(errVal) ? errVal : null;
      mags.push({ band: key, value: val, error: errorNum });
    }
    return mags;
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
  const fetchSED = useCallback(async () => {
    if (sourceMagnitudes.length === 0) return;
    setLoading(true);
    setError(null);
    try {
      const teff = sourceRow?.teff_gspphot;
      const body = {
        magnitudes: sourceMagnitudes,
        teff: typeof teff === "number" && isFinite(teff) ? teff : undefined,
      };
      const response = await apiClient.post<SEDApiResponse>("/modules/cosmic-queries/sed", body);
      setSedData(response.data);
    } catch (err) {
      setError(String(err));
      setSedData(null);
    } finally {
      setLoading(false);
    }
  }, [sourceMagnitudes, sourceRow]);

  // Use backend data if available, else client-side
  const displayPoints = useMemo(() => {
    if (sedData) {
      return sedData.wavelengths_um.map((wl, i) => ({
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
    return sedData.blackbody_wavelengths_um.map((wl, i) => ({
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
        <p>Click a source to view its SED</p>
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
          disabled={loading}
          className="rounded border border-graphite px-2 py-0.5 text-xs text-text-primary hover:bg-slate disabled:opacity-50"
        >
          {loading ? <LoadingSpinner size="sm" /> : "Fetch blackbody"}
        </button>
        {error && <span className="text-xs text-red-400">{error}</span>}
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
