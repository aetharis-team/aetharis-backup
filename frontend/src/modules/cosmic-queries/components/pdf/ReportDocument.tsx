import { Document } from "@react-pdf/renderer";
import type { AnomalyResponse } from "@/api/types";
import type { CatalogRow } from "../../types";
import ReportAnalysisPage from "./ReportAnalysisPage";
import type { ReportAnalysisPageLabels } from "./ReportAnalysisPage";
import ReportDataPage from "./ReportDataPage";
import type { ReportDataPageLabels } from "./ReportDataPage";

interface ReportDocumentProps {
  queryResults: CatalogRow[];
  anomalyResult: AnomalyResponse | null;
  skyViewImage: string | null;
  hrDiagramImage: string | null;
  metadata: {
    catalog?: string;
    target?: string;
    ra?: number;
    dec?: number;
    radius?: number;
    resultCount: number;
    date: string;
    user?: string;
  };
  dataPageLabels: ReportDataPageLabels;
  analysisPageLabels: ReportAnalysisPageLabels;
}

export default function ReportDocument({
  queryResults,
  anomalyResult,
  skyViewImage,
  hrDiagramImage,
  metadata,
  dataPageLabels,
  analysisPageLabels,
}: ReportDocumentProps) {
  return (
    <Document>
      <ReportDataPage metadata={metadata} queryResults={queryResults} skyViewImage={skyViewImage} labels={dataPageLabels} />

      {(hrDiagramImage || anomalyResult) && (
        <ReportAnalysisPage anomalyResult={anomalyResult} hrDiagramImage={hrDiagramImage} labels={analysisPageLabels} />
      )}
    </Document>
  );
}
