import { useState, useMemo, lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import { LoadingSpinner } from "@/shared/components";
import { useCosmicSelectionStore } from "../store/selectionStore";
import { computeAbsoluteMag } from "../utils/astronomyUtils";
import hrReferenceRaw from "../data/hr-reference.json";
import ColourColourDiagram from "./ColourColourDiagram";
import HistogramChart from "./HistogramChart";
import SEDChart from "./SEDChart";
import SourcePicker from "./SourcePicker";
import type { QueryResponse, AnomalyResponse } from "@/api/types";
import type {
  HRDataPoint,
  HRReferenceData,
  DiagramType,
  InteractionMode,
} from "../types";

const HRDiagram = lazy(() => import("./HRDiagram"));

const hrReferenceData = hrReferenceRaw as unknown as HRReferenceData;

interface ExploreDiagramPanelProps {
  searchResults: QueryResponse | null;
  crossmatchResults: QueryResponse | null;
  anomalyResult: AnomalyResponse | null;
}

const DIAGRAM_TABS: { id: DiagramType; labelKey: string }[] = [
  { id: "hr", labelKey: "cosmicQueries.diagrams.hr" },
  { id: "colourColour", labelKey: "cosmicQueries.diagrams.colourColour" },
  { id: "histogram", labelKey: "cosmicQueries.diagrams.histogram" },
  { id: "sed", labelKey: "cosmicQueries.diagrams.sed" },
];

export default function ExploreDiagramPanel({
  searchResults,
  crossmatchResults,
  anomalyResult,
}: ExploreDiagramPanelProps) {
  const { t } = useTranslation("modules");
  const [activeDiagram, setActiveDiagram] = useState<DiagramType>("hr");
  const [interactionMode, setInteractionMode] = useState<InteractionMode>("pan");
  const selectSources = useCosmicSelectionStore((s) => s.selectSources);
  const focusSource = useCosmicSelectionStore((s) => s.focusSource);

  const queryResults = crossmatchResults ?? searchResults;

  // Extract HR data points from query results
  const { points, totalSources, plottedCount } = useMemo(() => {
    if (!queryResults?.data?.length) {
      return { points: [] as HRDataPoint[], totalSources: 0, plottedCount: 0 };
    }

    const total = queryResults.data.length;
    const anomalyMap = new Map<string, string>();
    if (anomalyResult?.source_anomalies) {
      for (const [sourceId, info] of Object.entries(anomalyResult.source_anomalies)) {
        const severity = (info as Record<string, unknown>)?.severity;
        if (typeof severity === "string") {
          anomalyMap.set(sourceId, severity);
        }
      }
    }

    const hrPoints: HRDataPoint[] = [];
    for (const row of queryResults.data) {
      const mag = row.phot_g_mean_mag as number | undefined;
      const parallax = row.parallax as number | undefined;
      if (mag == null || parallax == null || parallax <= 0) continue;

      let bpRp = row.bp_rp as number | undefined;
      if (bpRp == null) {
        const bpMag = row.phot_bp_mean_mag as number | undefined;
        const rpMag = row.phot_rp_mean_mag as number | undefined;
        if (bpMag != null && rpMag != null) {
          bpRp = bpMag - rpMag;
        }
      }
      if (bpRp == null) continue;

      const sourceId = String(row.source_id ?? "");
      hrPoints.push({
        bp_rp: bpRp,
        abs_mag: computeAbsoluteMag(mag, parallax),
        source_id: sourceId || undefined,
        anomaly_severity: anomalyMap.get(sourceId) as HRDataPoint["anomaly_severity"],
      });
    }

    return { points: hrPoints, totalSources: total, plottedCount: hrPoints.length };
  }, [queryResults, anomalyResult]);

  const handleRectangleSelect = (ids: string[]) => {
    if (ids.length > 0) selectSources(ids);
  };

  const handlePointClick = (id: string) => {
    focusSource(id);
  };

  return (
    <div className="flex h-full flex-col gap-2 overflow-y-auto">
      <SourcePicker queryResults={queryResults} />

      {/* Diagram sub-tabs */}
      <div className="flex items-center gap-1 border-b border-graphite pb-1">
        {DIAGRAM_TABS.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveDiagram(tab.id)}
            className={`rounded-t px-3 py-1 text-xs font-medium transition-colors ${
              activeDiagram === tab.id
                ? "bg-slate text-text-primary"
                : "text-text-tertiary hover:text-text-secondary"
            }`}
          >
            {t(tab.labelKey)}
          </button>
        ))}

        {/* Pan/Select toggle */}
        <div className="ml-auto flex gap-1 rounded border border-graphite p-0.5">
          <button
            onClick={() => setInteractionMode("pan")}
            className={`rounded px-2 py-0.5 text-xs ${
              interactionMode === "pan"
                ? "bg-stellar text-white"
                : "text-text-tertiary hover:text-text-secondary"
            }`}
          >
            {t("cosmicQueries.mode.pan")}
          </button>
          <button
            onClick={() => setInteractionMode("select")}
            className={`rounded px-2 py-0.5 text-xs ${
              interactionMode === "select"
                ? "bg-[#ffd700] text-black"
                : "text-text-tertiary hover:text-text-secondary"
            }`}
          >
            {t("cosmicQueries.mode.select")}
          </button>
        </div>
      </div>

      {/* Active diagram */}
      <div className="flex-1 min-h-0">
        {activeDiagram === "hr" && (
          <>
            {!queryResults || queryResults.data.length === 0 ? (
              <div className="flex flex-col items-center justify-center gap-3 py-16 text-text-secondary">
                <span className="text-4xl">[ ]</span>
                <p>{t("cosmicQueries.diagram.empty")}</p>
              </div>
            ) : plottedCount === 0 ? (
              <div className="flex flex-col items-center justify-center gap-3 py-16 text-text-secondary">
                <p>{t("cosmicQueries.diagram.insufficientData")}</p>
              </div>
            ) : (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <h3 className="font-display text-sm font-semibold text-text-primary">
                    {t("cosmicQueries.diagram.title")}
                  </h3>
                  <span className="text-xs text-text-secondary">
                    {t("cosmicQueries.diagram.dataQuality", { plotted: plottedCount, total: totalSources })}
                  </span>
                </div>
                <Suspense fallback={<LoadingSpinner />}>
                  <HRDiagram
                    queryPoints={points}
                    referenceData={hrReferenceData}
                    interactionMode={interactionMode}
                    onPointClick={handlePointClick}
                    onRectangleSelect={handleRectangleSelect}
                  />
                </Suspense>
              </div>
            )}
          </>
        )}

        {activeDiagram === "colourColour" && queryResults && (
          <ColourColourDiagram
            data={queryResults.data}
            interactionMode={interactionMode}
            onRectangleSelect={handleRectangleSelect}
          />
        )}

        {activeDiagram === "histogram" && queryResults && (
          <HistogramChart data={queryResults.data} />
        )}

        {activeDiagram === "sed" && queryResults && (
          <SEDChart data={queryResults.data} />
        )}
      </div>
    </div>
  );
}
