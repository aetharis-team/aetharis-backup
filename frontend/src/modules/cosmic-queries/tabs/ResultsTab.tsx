import { useState, useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import ResultsTable from "../components/ResultsTable";
import SourceDetailPanel from "../components/SourceDetailPanel";
import SkyViewPanel from "../components/SkyViewPanel";
import PDFExportButton from "../components/PDFExportButton";
import type { QueryResponse, AnomalyResponse } from "@/api/types";
import type { CatalogRow, ExportQueryContext } from "../types";
import { useCatalogs, useExportCatalog } from "../hooks";
import { findSourceId, findField, RA_KEYS, DEC_KEYS, mapToAladinSources, buildAnomalyMap } from "../utils/sourceUtils";
import { triggerDownload } from "../utils/downloadUtils";

interface ResultsTabProps {
  searchResults: QueryResponse | null;
  crossmatchResults: QueryResponse | null;
  anomalyResult?: AnomalyResponse | null;
  onDetectAnomalies: (data: CatalogRow[]) => void;
  exportContext?: ExportQueryContext | null;
}

export default function ResultsTab({ searchResults, crossmatchResults, anomalyResult, onDetectAnomalies, exportContext }: ResultsTabProps) {
  const { t } = useTranslation("modules");
  const queryResults = crossmatchResults ?? searchResults;
  const data = useMemo(() => queryResults?.data ?? [], [queryResults?.data]);
  const { data: catalogsData } = useCatalogs();
  const columnMeta = useMemo(() => {
    const catalogKey = queryResults?.catalog;
    if (!catalogKey || !catalogsData?.catalogs) return undefined;
    return catalogsData.catalogs[catalogKey]?.columns;
  }, [queryResults?.catalog, catalogsData]);
  const [selectedSourceId, setSelectedSourceId] = useState<string | null>(null);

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
  const anomalyMap = useMemo(() => buildAnomalyMap(anomalyResult ?? null), [anomalyResult]);

  const selectedSource = useMemo(() => {
    if (!selectedSourceId) return null;
    return data.find((row) => findSourceId(row) === selectedSourceId) ?? null;
  }, [data, selectedSourceId]);

  const selectedAnomalyInfo = useMemo(() => {
    if (!selectedSourceId || !anomalyMap) return null;
    return anomalyMap.get(selectedSourceId) ?? null;
  }, [selectedSourceId, anomalyMap]);

  const canExport = data.length > 0 && exportContext != null;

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
            columnMeta={columnMeta}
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
