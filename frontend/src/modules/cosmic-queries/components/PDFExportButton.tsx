import { useState, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import { report } from "@/shared/utils/errorReporter";
import type { AnomalyResponse } from "@/api/types";
import type { CatalogRow } from "../types";

interface PDFExportButtonProps {
  queryResults: CatalogRow[];
  anomalyResult: AnomalyResponse | null;
  disabled?: boolean;
}

export default function PDFExportButton({
  queryResults,
  anomalyResult,
  disabled = false,
}: PDFExportButtonProps) {
  const { t } = useTranslation("modules");
  const [isExporting, setIsExporting] = useState(false);

  const handleExport = useCallback(async () => {
    if (queryResults.length === 0) return;
    setIsExporting(true);

    try {
      // Dynamic imports to avoid bundle impact
      const [{ pdf }, { default: ReportDocument }] = await Promise.all([
        import("@react-pdf/renderer"),
        import("./pdf/ReportDocument"),
      ]);

      // Capture sky view canvas
      let skyViewImage: string | null = null;
      try {
        const aladinCanvas = document.querySelector<HTMLCanvasElement>(
          ".aladin-container canvas",
        );
        if (aladinCanvas) {
          skyViewImage = aladinCanvas.toDataURL("image/png");
        }
      } catch {
        // WebGL canvas may not support toDataURL without preserveDrawingBuffer
      }

      // Capture HR diagram
      let hrDiagramImage: string | null = null;
      try {
        const hrTarget = document.getElementById("hr-diagram-capture-target");
        if (hrTarget) {
          const html2canvas = (await import("html2canvas")).default;
          const canvas = await html2canvas(hrTarget, {
            backgroundColor: "#0a0a0f",
            scale: 2,
          });
          hrDiagramImage = canvas.toDataURL("image/png");
        }
      } catch {
        // html2canvas may fail on some SVG elements
      }

      const metadata = {
        catalog: queryResults[0]?.catalog as string | undefined,
        resultCount: queryResults.length,
        date: new Date().toLocaleDateString(),
      };

      const shown = Math.min(queryResults.length, 50);
      const dataPageLabels = {
        title: t("cosmicQueries.report.title"),
        subtitle: t("cosmicQueries.report.subtitle"),
        queryParameters: t("cosmicQueries.report.queryParameters"),
        catalog: t("cosmicQueries.report.catalog"),
        target: t("cosmicQueries.report.target"),
        ra: t("cosmicQueries.report.ra"),
        dec: t("cosmicQueries.report.dec"),
        radius: t("cosmicQueries.report.radius"),
        results: t("cosmicQueries.report.results"),
        skyView: t("cosmicQueries.report.skyView"),
        resultsShowing: t("cosmicQueries.report.resultsShowing", { shown, total: queryResults.length }),
      };

      const analysisPageLabels = {
        hrDiagram: t("cosmicQueries.report.hrDiagram"),
        anomalyAnalysis: t("cosmicQueries.report.anomalyAnalysis"),
        totalSources: t("cosmicQueries.report.totalSources"),
        withAnomalies: t("cosmicQueries.report.withAnomalies"),
        anomalyRate: t("cosmicQueries.report.anomalyRate"),
        byType: t("cosmicQueries.report.byType"),
        source: t("cosmicQueries.report.source"),
        score: t("cosmicQueries.report.score"),
        footer: t("cosmicQueries.report.footer"),
      };

      const blob = await pdf(
        ReportDocument({
          queryResults,
          anomalyResult,
          skyViewImage,
          hrDiagramImage,
          metadata,
          dataPageLabels,
          analysisPageLabels,
        }),
      ).toBlob();

      // Trigger download
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `cosmic-queries-report-${Date.now()}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      report(err);
    } finally {
      setIsExporting(false);
    }
  }, [queryResults, anomalyResult, t]);

  return (
    <Button
      variant="ghost"
      size="sm"
      onClick={handleExport}
      disabled={disabled || isExporting}
      isLoading={isExporting}
    >
      {isExporting
        ? t("cosmicQueries.results.exportingPdf")
        : t("cosmicQueries.results.exportPdf")}
    </Button>
  );
}
