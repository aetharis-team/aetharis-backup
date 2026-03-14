import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import HRDiagram from "../components/HRDiagram";
import { useHRReferenceData } from "../hooks/useHRReferenceData";
import { LoadingSpinner } from "@/shared/components";
import type { QueryResponse, AnomalyResponse, HRDataPoint } from "../types";

interface DiagramTabProps {
  searchResults: QueryResponse | null;
  crossmatchResults: QueryResponse | null;
  anomalyResult: AnomalyResponse | null;
}

export function computeAbsoluteMag(apparentMag: number, parallax: number): number {
  // M = m - 5 * log10(1000/parallax) + 5 = m + 5 * log10(parallax/1000) + 5
  return apparentMag + 5 * Math.log10(parallax / 1000) + 5;
}

export default function DiagramTab({ searchResults, crossmatchResults, anomalyResult }: DiagramTabProps) {
  const { t } = useTranslation("modules");
  const referenceQuery = useHRReferenceData();

  const queryResults = crossmatchResults ?? searchResults;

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

      // BP-RP color index: prefer direct, fallback to computing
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

  // Empty state
  if (!queryResults || queryResults.data.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-16 text-text-secondary">
        <span className="text-4xl">[ ]</span>
        <p>{t("cosmicQueries.diagram.empty")}</p>
      </div>
    );
  }

  // Insufficient data
  if (plottedCount === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-16 text-text-secondary">
        <p>{t("cosmicQueries.diagram.insufficientData")}</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-display text-lg font-semibold text-text-primary">
          {t("cosmicQueries.diagram.title")}
        </h3>
        <span className="text-xs text-text-secondary">
          {t("cosmicQueries.diagram.dataQuality", {
            plotted: plottedCount,
            total: totalSources,
          })}
        </span>
      </div>

      {referenceQuery.isLoading ? (
        <div className="flex items-center justify-center py-16">
          <LoadingSpinner />
        </div>
      ) : referenceQuery.data ? (
        <HRDiagram queryPoints={points} referenceData={referenceQuery.data} />
      ) : (
        <HRDiagram
          queryPoints={points}
          referenceData={{ grid: [], xRange: [-0.5, 2.0], yRange: [-2, 14] }}
        />
      )}
    </div>
  );
}
