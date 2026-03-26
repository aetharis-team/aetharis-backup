import { useMemo, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import ResultsTable from "./ResultsTable";
import SkyViewPanel from "./SkyViewPanel";
import PDFExportButton from "./PDFExportButton";
import SourceDetailDrawer from "./SourceDetailDrawer";
import { useCosmicSelectionStore, useIsSelectionActive } from "../store/selectionStore";
import type { QueryResponse, AnomalyResponse } from "@/api/types";
import type { CatalogRow, ExportQueryContext } from "../types";
import { useCatalogs, useExportCatalog } from "../hooks";
import { findSourceId, findField, RA_KEYS, DEC_KEYS, mapToAladinSources, buildAnomalyMap } from "../utils/sourceUtils";
import { triggerDownload } from "../utils/downloadUtils";

interface ExploreLeftPanelProps {
  searchResults: QueryResponse | null;
  crossmatchResults: QueryResponse | null;
  anomalyResult: AnomalyResponse | null;
  onDetectAnomalies: (data: CatalogRow[]) => void;
  exportContext?: ExportQueryContext | null;
}

export default function ExploreLeftPanel({
  searchResults,
  crossmatchResults,
  anomalyResult,
  onDetectAnomalies,
  exportContext,
}: ExploreLeftPanelProps) {
  const { t } = useTranslation("modules");
  const queryResults = crossmatchResults ?? searchResults;
  const data = useMemo(() => queryResults?.data ?? [], [queryResults?.data]);
  const { data: catalogsData } = useCatalogs();
  const columnMeta = useMemo(() => {
    const catalogKey = queryResults?.catalog;
    if (!catalogKey || !catalogsData?.catalogs) return undefined;
    return catalogsData.catalogs[catalogKey]?.columns;
  }, [queryResults?.catalog, catalogsData]);
  const isSelectionActive = useIsSelectionActive();
  const selectedSourceIds = useCosmicSelectionStore((s) => s.selectedSourceIds);
  const focusSource = useCosmicSelectionStore((s) => s.focusSource);

  const { mutate: exportMutate, isPending: isExporting } = useExportCatalog();

  const handleExport = useCallback(
    (format: "csv" | "votable") => {
      if (!exportContext) return;
      exportMutate(
        { format, ...exportContext },
        {
          onSuccess: (blob) => {
            const ext = format === "votable" ? "vot" : "csv";
            triggerDownload(blob, `${exportContext.catalog_name}.${ext}`);
          },
        },
      );
    },
    [exportContext, exportMutate],
  );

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

  const canExport = data.length > 0 && exportContext != null;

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
          {queryResults.has_more && !queryResults.is_truncated && (
            <span className="ml-2 text-signal">
              {t("cosmicQueries.results.hasMore", { total: queryResults.total_fetched })}
            </span>
          )}
        </p>
        <div className="flex gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => handleExport("csv")}
            disabled={!canExport || isExporting}
          >
            {t("cosmicQueries.results.exportCsv")}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => handleExport("votable")}
            disabled={!canExport || isExporting}
          >
            {t("cosmicQueries.results.exportVotable")}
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
          columnMeta={columnMeta}
          selectedSourceId={focusedSourceId}
          onRowClick={handleRowClick}
        />
      </div>

      {/* Drawer (fixed overlay, not in flow) */}
      <SourceDetailDrawer data={data} anomalyMap={anomalyMap} />
    </div>
  );
}
