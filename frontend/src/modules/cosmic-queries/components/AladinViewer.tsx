import { useRef, useEffect, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { LoadingSpinner } from "@/shared/components";
import { useAladinViewer } from "../hooks/useAladinViewer";
import type { AladinSource, AladinCatalog } from "aladin-lite";
import type { AladinSourceData, SourceAnomalyInfo, SurveyId, ProjectionId, AnomalySeverity } from "../types";

const MAX_SOURCES = 500;

const SEVERITY_COLORS: Record<AnomalySeverity, string> = {
  high: "#f85149",
  medium: "#d29922",
  low: "#e3a547",
};
const NORMAL_COLOR = "#3fb950";

interface AladinViewerProps {
  ra: number;
  dec: number;
  fov?: number;
  survey: SurveyId;
  projection?: ProjectionId;
  showGrid?: boolean;
  sources: AladinSourceData[];
  anomalyMap: Map<string, SourceAnomalyInfo> | null;
  selectedSourceId: string | null;
  showAnomaliesOnly: boolean;
  showProperMotion?: boolean;
  onSourceClick: (sourceId: string | null) => void;
  onPositionChange?: (ra: number, dec: number, fov: number) => void;
}

export default function AladinViewer({
  ra,
  dec,
  fov = 0.5,
  survey,
  projection,
  showGrid,
  sources,
  anomalyMap,
  selectedSourceId,
  showAnomaliesOnly,
  showProperMotion = false,
  onSourceClick,
  onPositionChange,
}: AladinViewerProps) {
  const { t } = useTranslation("modules");
  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const pmDebounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const catalogsRef = useRef<{
    normal: AladinCatalog;
    high: AladinCatalog;
    medium: AladinCatalog;
    low: AladinCatalog;
  } | null>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const { aladinRef, status, error, gotoRaDec } = useAladinViewer({
    containerRef,
    ra,
    dec,
    fov,
    survey,
    projection,
    showGrid,
  });

  // Set up event listeners once ready
  useEffect(() => {
    const aladin = aladinRef.current;
    if (status !== "ready" || !aladin) return;

    const handleObjectClicked = (object: AladinSource | null) => {
      const sourceId = object?.data?.source_id;
      if (sourceId) {
        onSourceClick(String(sourceId));
      } else {
        onSourceClick(null);
      }
    };
    aladin.on("objectClicked", handleObjectClicked);

    const handlePositionChanged = ({ ra: newRa, dec: newDec }: { ra: number; dec: number }) => {
      const currentFov = aladin.getFov();
      onPositionChange?.(newRa, newDec, currentFov[0]);
    };

    if (onPositionChange) {
      aladin.on("positionChanged", handlePositionChanged);
    }

    return () => {
      aladin.on("objectClicked", null);
      aladin.on("positionChanged", null);
    };
  }, [status, aladinRef, onSourceClick, onPositionChange]);

  // Create catalogs once when Aladin is ready (avoids accumulation on repopulate)
  useEffect(() => {
    if (status !== "ready" || !aladinRef.current || catalogsRef.current) return;

    import("aladin-lite").then((mod) => {
      const A = mod.default;
      const aladin = aladinRef.current;
      if (!aladin) return;

      const normal = A.catalog({ color: NORMAL_COLOR, sourceSize: 14, name: "sources" });
      const high = A.catalog({ color: SEVERITY_COLORS.high, sourceSize: 16, name: "anomalies-high" });
      const medium = A.catalog({ color: SEVERITY_COLORS.medium, sourceSize: 16, name: "anomalies-medium" });
      const low = A.catalog({ color: SEVERITY_COLORS.low, sourceSize: 16, name: "anomalies-low" });

      [normal, high, medium, low].forEach((c) => aladin.addCatalog(c));
      catalogsRef.current = { normal, high, medium, low };
    }).catch((err: unknown) => {
      console.warn("[AladinViewer] Failed to init catalogs:", err);
    });
  }, [status, aladinRef]);

  // Populate catalogs (debounced) -- reuses existing catalog instances
  const populateCatalogs = useCallback(() => {
    const cats = catalogsRef.current;
    if (!cats) return;

    import("aladin-lite").then((mod) => {
      const A = mod.default;

      cats.normal.removeAll();
      cats.high.removeAll();
      cats.medium.removeAll();
      cats.low.removeAll();

      const displaySources = sources.slice(0, MAX_SOURCES);
      const buckets = {
        normal: [] as AladinSource[],
        high: [] as AladinSource[],
        medium: [] as AladinSource[],
        low: [] as AladinSource[],
      };

      for (const src of displaySources) {
        const info = anomalyMap?.get(src.source_id);
        const data = { ...src };
        if (info) {
          buckets[info.severity].push(A.source(src.ra, src.dec, data));
        } else if (!showAnomaliesOnly) {
          buckets.normal.push(A.source(src.ra, src.dec, data));
        }
      }

      cats.normal.addSources(buckets.normal);
      cats.high.addSources(buckets.high);
      cats.medium.addSources(buckets.medium);
      cats.low.addSources(buckets.low);
    }).catch((err: unknown) => {
      console.warn("[AladinViewer] Failed to populate catalogs:", err);
    });
  }, [sources, anomalyMap, showAnomaliesOnly]);

  useEffect(() => {
    if (status !== "ready") return;

    if (debounceRef.current) {
      clearTimeout(debounceRef.current);
    }
    debounceRef.current = setTimeout(populateCatalogs, 300);

    return () => {
      if (debounceRef.current) {
        clearTimeout(debounceRef.current);
      }
    };
  }, [status, populateCatalogs]);

  // Center on selected source
  useEffect(() => {
    if (!selectedSourceId || status !== "ready") return;
    const src = sources.find((s) => s.source_id === selectedSourceId);
    if (src) {
      gotoRaDec(src.ra, src.dec);
    }
  }, [selectedSourceId, sources, gotoRaDec, status]);

  // Draw proper motion vectors on canvas overlay
  const drawPMVectors = useCallback(() => {
    const canvas = canvasRef.current;
    const aladin = aladinRef.current;
    if (!canvas || !aladin || !showProperMotion) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const container = containerRef.current;
    if (!container) return;
    const { width, height } = container.getBoundingClientRect();
    canvas.width = width;
    canvas.height = height;
    ctx.clearRect(0, 0, width, height);

    const currentFov = aladin.getFov();
    const fovDeg = currentFov[0];
    // Scale: 1 mas/yr arrow length in pixels (proportional to zoom)
    const pixPerMasYr = Math.max(0.5, 50 / fovDeg);

    for (const src of sources.slice(0, MAX_SOURCES)) {
      const pmra = src.pmra as number | undefined;
      const pmdec = src.pmdec as number | undefined;
      if (typeof pmra !== "number" || typeof pmdec !== "number") continue;
      if (!isFinite(pmra) || !isFinite(pmdec)) continue;

      const pix = aladin.world2pix(src.ra, src.dec);
      if (!pix || pix[0] < 0 || pix[0] > width || pix[1] < 0 || pix[1] > height) continue;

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
  }, [showProperMotion, sources, aladinRef, containerRef]);

  // Redraw PM vectors on position change (debounced)
  useEffect(() => {
    const aladin = aladinRef.current;
    if (status !== "ready" || !aladin || !showProperMotion) {
      // Clear canvas when PM toggled off
      const canvas = canvasRef.current;
      if (canvas) {
        const ctx = canvas.getContext("2d");
        ctx?.clearRect(0, 0, canvas.width, canvas.height);
      }
      return;
    }

    drawPMVectors();

    const handlePositionChanged = () => {
      if (pmDebounceRef.current) clearTimeout(pmDebounceRef.current);
      pmDebounceRef.current = setTimeout(drawPMVectors, 50);
    };

    aladin.on("positionChanged", handlePositionChanged);

    return () => {
      aladin.on("positionChanged", null);
      if (pmDebounceRef.current) clearTimeout(pmDebounceRef.current);
    };
  }, [status, showProperMotion, drawPMVectors, aladinRef]);

  return (
    <div className="relative h-full w-full" style={{ isolation: "isolate" }}>
      {/* Container always rendered so ref is attached for init */}
      <div
        ref={containerRef}
        data-testid="aladin-container"
        className="h-full w-full overflow-hidden"
      />

      {/* PM vectors canvas overlay */}
      <canvas
        ref={canvasRef}
        className="pointer-events-none absolute inset-0 z-[5]"
        style={{ display: showProperMotion ? "block" : "none" }}
      />

      {/* Loading overlay */}
      {(status === "loading" || status === "idle") && (
        <div className="absolute inset-0 flex items-center justify-center bg-obsidian">
          <div className="flex flex-col items-center gap-3">
            <LoadingSpinner size="lg" />
            <span className="text-xs text-text-tertiary">
              {t("cosmicQueries.skyView.loading")}
            </span>
          </div>
        </div>
      )}

      {/* Error overlay */}
      {status === "error" && (
        <div className="absolute inset-0 flex items-center justify-center bg-obsidian">
          <div className="flex flex-col items-center gap-2 text-center">
            <p className="text-sm text-red-400">{t("cosmicQueries.skyView.error")}</p>
            {error && <p className="text-xs text-text-tertiary">{error}</p>}
            <a
              href="https://aladin.cds.unistra.fr/AladinLite/"
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-stellar hover:underline"
            >
              {t("cosmicQueries.skyView.errorLink")}
            </a>
          </div>
        </div>
      )}

      {/* WebGL2 unavailable overlay */}
      {status === "no-webgl2" && (
        <div className="absolute inset-0 flex items-center justify-center bg-obsidian">
          <div className="flex flex-col items-center gap-2 text-center px-4">
            <p className="text-sm text-amber-400">{t("cosmicQueries.skyView.noWebGL2")}</p>
            <a
              href="https://aladin.cds.unistra.fr/AladinLite/"
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-stellar hover:underline"
            >
              {t("cosmicQueries.skyView.noWebGL2Link")}
            </a>
          </div>
        </div>
      )}

      {/* Truncation warning */}
      {status === "ready" && sources.length > MAX_SOURCES && (
        <div className="absolute bottom-1 left-1 rounded bg-obsidian/80 px-2 py-0.5 text-xs text-amber-400">
          {t("cosmicQueries.skyView.truncated", { max: MAX_SOURCES, total: sources.length })}
        </div>
      )}
    </div>
  );
}
