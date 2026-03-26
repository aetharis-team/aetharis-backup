import { useState, useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import ResultsTable from "../components/ResultsTable";
import SourceDetailPanel from "../components/SourceDetailPanel";
import SkyViewPanel from "../components/SkyViewPanel";
import PDFExportButton from "../components/PDFExportButton";
import type { QueryResponse, AnomalyResponse } from "@/api/types";
import type { AladinSourceData, SourceAnomalyInfo, AnomalySeverity } from "../types";
import { findSourceId } from "../utils/sourceUtils";

interface ResultsTabProps {
  searchResults: QueryResponse | null;
  crossmatchResults: QueryResponse | null;
  anomalyResult?: AnomalyResponse | null;
  onDetectAnomalies: (data: Record<string, unknown>[]) => void;
}

function exportCSV(data: Record<string, unknown>[]) {
  if (data.length === 0) return;
  const first = data[0];
  if (!first) return;
  const headers = Object.keys(first);
  const rows = data.map((row) =>
    headers.map((h) => {
      const val = row[h];
      const str = val != null ? String(val) : "";
      // RFC 4180: quote if contains comma, quote, or newline; double internal quotes
      if (str.includes(",") || str.includes('"') || str.includes("\n")) {
        return `"${str.replace(/"/g, '""')}"`;
      }
      return str;
    }).join(","),
  );
  const csv = [headers.join(","), ...rows].join("\n");
  const blob = new Blob([csv], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "cosmic-queries-results.csv";
  a.click();
  URL.revokeObjectURL(url);
}

// RA/Dec field name variants from different catalogs
const RA_KEYS = ["ra", "RA", "_RAJ2000", "ra_ep2000", "RAJ2000"];
const DEC_KEYS = ["dec", "Dec", "DEC", "_DEJ2000", "dec_ep2000", "DEJ2000"];
function findField(row: Record<string, unknown>, keys: string[]): number | null {
  for (const key of keys) {
    const val = row[key];
    if (val != null && typeof val === "number") return val;
    if (val != null && typeof val === "string") {
      const parsed = parseFloat(val);
      if (!isNaN(parsed)) return parsed;
    }
  }
  return null;
}

function mapToAladinSources(data: Record<string, unknown>[]): AladinSourceData[] {
  const result: AladinSourceData[] = [];
  for (const row of data) {
    const ra = findField(row, RA_KEYS);
    const dec = findField(row, DEC_KEYS);
    const sourceId = findSourceId(row);
    if (ra != null && dec != null && sourceId) {
      result.push({ source_id: sourceId, ra, dec, ...row });
    }
  }
  return result;
}

function buildAnomalyMap(anomalyResult: AnomalyResponse | null | undefined): Map<string, SourceAnomalyInfo> | null {
  if (!anomalyResult?.source_anomalies) return null;
  const map = new Map<string, SourceAnomalyInfo>();
  const sourceAnomalies = anomalyResult.source_anomalies as Record<
    string,
    { score?: number; severity?: string; anomaly_count?: number }
  >;
  for (const [sourceId, info] of Object.entries(sourceAnomalies)) {
    map.set(sourceId, {
      score: info.score ?? 0,
      severity: (info.severity as AnomalySeverity) ?? "low",
      anomaly_count: info.anomaly_count ?? 0,
    });
  }
  return map;
}

export default function ResultsTab({ searchResults, crossmatchResults, anomalyResult, onDetectAnomalies }: ResultsTabProps) {
  const { t } = useTranslation("modules");
  const queryResults = crossmatchResults ?? searchResults;
  const data = useMemo(() => queryResults?.data ?? [], [queryResults?.data]);
  const [selectedSourceId, setSelectedSourceId] = useState<string | null>(null);

  const handleExport = useCallback(() => {
    exportCSV(data);
  }, [data]);

  const handleDetect = useCallback(() => {
    onDetectAnomalies(data);
  }, [data, onDetectAnomalies]);

  const handleSourceClick = useCallback((sourceId: string | null) => {
    setSelectedSourceId(sourceId);
  }, []);

  const handleRowClick = useCallback((sourceId: string) => {
    setSelectedSourceId(sourceId);
  }, []);

  // Derive center RA/Dec from first result or query params
  const centerCoords = useMemo(() => {
    if (data.length === 0) return { ra: 0, dec: 0 };
    const first = data[0];
    if (!first) return { ra: 0, dec: 0 };
    const ra = findField(first, RA_KEYS);
    const dec = findField(first, DEC_KEYS);
    return { ra: ra ?? 0, dec: dec ?? 0 };
  }, [data]);

  const aladinSources = useMemo(() => mapToAladinSources(data), [data]);
  const anomalyMap = useMemo(() => buildAnomalyMap(anomalyResult), [anomalyResult]);

  const selectedSource = useMemo(() => {
    if (!selectedSourceId) return null;
    return data.find((row) => findSourceId(row) === selectedSourceId) ?? null;
  }, [data, selectedSourceId]);

  const selectedAnomalyInfo = useMemo(() => {
    if (!selectedSourceId || !anomalyMap) return null;
    return anomalyMap.get(selectedSourceId) ?? null;
  }, [selectedSourceId, anomalyMap]);

  if (!queryResults) {
    return (
      <p className="text-sm text-text-tertiary">
        {t("cosmicQueries.results.empty")}
      </p>
    );
  }

  return (
    <div className="space-y-4">
      {/* Summary */}
      <div className="flex items-center justify-between">
        <p className="text-sm text-text-secondary">
          {t("cosmicQueries.results.result", { count: queryResults.count })}
          {queryResults.catalog ? ` ${t("cosmicQueries.results.from")} ${queryResults.catalog}` : ""}
          {queryResults.is_truncated && (
            <span className="ml-2 text-text-warning">
              {t("cosmicQueries.results.truncated", { total: queryResults.total_fetched })}
            </span>
          )}
          {queryResults.has_more && !queryResults.is_truncated && (
            <span className="ml-2 text-signal">
              {t("cosmicQueries.results.hasMore", { total: queryResults.total_fetched })}
            </span>
          )}
        </p>
        <div className="flex gap-2">
          <Button variant="ghost" size="sm" onClick={handleExport} disabled={data.length === 0}>
            {t("cosmicQueries.results.exportCsv")}
          </Button>
          <PDFExportButton queryResults={data} anomalyResult={anomalyResult ?? null} disabled={data.length === 0} />
          <Button variant="secondary" size="sm" onClick={handleDetect} disabled={data.length === 0}>
            {t("cosmicQueries.results.detectAnomalies")}
          </Button>
        </div>
      </div>

      {/* Sky View Panel */}
      {data.length > 0 && (
        <SkyViewPanel
          ra={centerCoords.ra}
          dec={centerCoords.dec}
          sources={aladinSources}
          anomalyMap={anomalyMap}
          selectedSourceId={selectedSourceId}
          onSourceClick={handleSourceClick}
        />
      )}

      {/* Table + Detail panel */}
      <div className="flex gap-4">
        <div className="min-w-0 flex-1">
          <ResultsTable
            data={data}
            selectedSourceId={selectedSourceId}
            onRowClick={handleRowClick}
          />
        </div>
        {selectedSourceId && (
          <SourceDetailPanel
            source={selectedSource}
            sourceId={selectedSourceId}
            anomalyInfo={selectedAnomalyInfo}
            onClose={() => setSelectedSourceId(null)}
          />
        )}
      </div>
    </div>
  );
}
