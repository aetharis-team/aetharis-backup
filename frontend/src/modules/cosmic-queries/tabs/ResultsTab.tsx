import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import ResultsTable from "../components/ResultsTable";
import type { QueryResponse } from "../types";

interface ResultsTabProps {
  queryResults: QueryResponse | null;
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
      return str.includes(",") ? `"${str}"` : str;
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

export default function ResultsTab({ queryResults, onDetectAnomalies }: ResultsTabProps) {
  const { t } = useTranslation("modules");
  const data = queryResults?.data ?? [];

  const handleExport = useCallback(() => {
    exportCSV(data);
  }, [data]);

  const handleDetect = useCallback(() => {
    onDetectAnomalies(data);
  }, [data, onDetectAnomalies]);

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
        </p>
        <div className="flex gap-2">
          <Button variant="ghost" size="sm" onClick={handleExport} disabled={data.length === 0}>
            {t("cosmicQueries.results.exportCsv")}
          </Button>
          <Button variant="secondary" size="sm" onClick={handleDetect} disabled={data.length === 0}>
            {t("cosmicQueries.results.detectAnomalies")}
          </Button>
        </div>
      </div>

      {/* Table */}
      <ResultsTable data={data} />
    </div>
  );
}
