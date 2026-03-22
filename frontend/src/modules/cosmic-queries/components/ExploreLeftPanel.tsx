import { useMemo, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import ResultsTable from "./ResultsTable";
import SkyViewPanel from "./SkyViewPanel";
import PDFExportButton from "./PDFExportButton";
import SourceDetailDrawer from "./SourceDetailDrawer";
import { useCosmicSelectionStore, useIsSelectionActive } from "../store/selectionStore";
import type { QueryResponse, AnomalyResponse } from "@/api/types";
import type { AladinSourceData, SourceAnomalyInfo, AnomalySeverity } from "../types";

interface ExploreLeftPanelProps {
  searchResults: QueryResponse | null;
  crossmatchResults: QueryResponse | null;
  anomalyResult: AnomalyResponse | null;
  onDetectAnomalies: (data: Record<string, unknown>[]) => void;
}

const RA_KEYS = ["ra", "RA", "_RAJ2000", "ra_ep2000", "RAJ2000"];
const DEC_KEYS = ["dec", "Dec", "DEC", "_DEJ2000", "dec_ep2000", "DEJ2000"];
const SOURCE_ID_KEYS = ["source_id", "SOURCE_ID", "DESIGNATION", "designation"];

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

function findSourceId(row: Record<string, unknown>): string | null {
  for (const key of SOURCE_ID_KEYS) {
    if (row[key] != null) return String(row[key]);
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

function buildAnomalyMap(anomalyResult: AnomalyResponse | null): Map<string, SourceAnomalyInfo> | null {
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

function exportCSV(data: Record<string, unknown>[]) {
  if (data.length === 0) return;
  const first = data[0];
  if (!first) return;
  const headers = Object.keys(first);
  const rows = data.map((row) =>
    headers.map((h) => {
      const val = row[h];
      const str = val != null ? String(val) : "";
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

export default function ExploreLeftPanel({
  searchResults,
  crossmatchResults,
  anomalyResult,
  onDetectAnomalies,
}: ExploreLeftPanelProps) {
  const { t } = useTranslation("modules");
  const queryResults = crossmatchResults ?? searchResults;
  const data = useMemo(() => queryResults?.data ?? [], [queryResults?.data]);
  const isSelectionActive = useIsSelectionActive();
  const selectedSourceIds = useCosmicSelectionStore((s) => s.selectedSourceIds);
  const focusSource = useCosmicSelectionStore((s) => s.focusSource);

  const handleExport = useCallback(() => exportCSV(data), [data]);
  const handleDetect = useCallback(() => onDetectAnomalies(data), [data, onDetectAnomalies]);

  const handleSourceClick = useCallback(
    (sourceId: string | null) => {
      if (sourceId) focusSource(sourceId);
    },
    [focusSource],
  );

  const handleRowClick = useCallback(
    (sourceId: string) => focusSource(sourceId),
    [focusSource],
  );

  const centerCoords = useMemo(() => {
    if (data.length === 0) return { ra: 0, dec: 0 };
    const first = data[0];
    if (!first) return { ra: 0, dec: 0 };
    return { ra: findField(first, RA_KEYS) ?? 0, dec: findField(first, DEC_KEYS) ?? 0 };
  }, [data]);

  const aladinSources = useMemo(() => mapToAladinSources(data), [data]);
  const anomalyMap = useMemo(() => buildAnomalyMap(anomalyResult), [anomalyResult]);

  // Filter table data when selection is active
  const tableData = useMemo(() => {
    if (!isSelectionActive) return data;
    return data.filter((row) => {
      const id = findSourceId(row);
      return id != null && id in selectedSourceIds;
    });
  }, [data, isSelectionActive, selectedSourceIds]);

  const focusedSourceId = useCosmicSelectionStore((s) => s.focusedSourceId);

  if (!queryResults) {
    return (
      <p className="text-sm text-text-tertiary">
        {t("cosmicQueries.results.empty")}
      </p>
    );
  }

  return (
    <div className="flex h-full flex-col gap-3 overflow-y-auto">
      {/* Summary bar */}
      <div className="flex items-center justify-between">
        <p className="text-sm text-text-secondary">
          {t("cosmicQueries.results.result", { count: queryResults.count })}
          {queryResults.catalog ? ` ${t("cosmicQueries.results.from")} ${queryResults.catalog}` : ""}
          {queryResults.is_truncated && (
            <span className="ml-2 text-text-warning">
              {t("cosmicQueries.results.truncated", { total: queryResults.total_fetched })}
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

      {/* Aladin Sky View */}
      {data.length > 0 && (
        <SkyViewPanel
          ra={centerCoords.ra}
          dec={centerCoords.dec}
          sources={aladinSources}
          anomalyMap={anomalyMap}
          selectedSourceId={focusedSourceId}
          onSourceClick={handleSourceClick}
        />
      )}

      {/* Table */}
      <div className="min-w-0 flex-1">
        {isSelectionActive && (
          <div className="mb-2 rounded border border-[#ffd700]/30 bg-[#ffd700]/5 px-2 py-1 text-xs text-text-secondary">
            {tableData.length}/{data.length} sources
          </div>
        )}
        <ResultsTable
          data={tableData}
          selectedSourceId={focusedSourceId}
          onRowClick={handleRowClick}
        />
      </div>

      {/* Drawer (fixed overlay, not in flow) */}
      <SourceDetailDrawer data={data} anomalyMap={anomalyMap} />
    </div>
  );
}
