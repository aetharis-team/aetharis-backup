import { Document } from "@react-pdf/renderer";
import type { AnomalyResponse } from "@/api/types";
import ReportAnalysisPage from "./ReportAnalysisPage";
import ReportDataPage from "./ReportDataPage";

interface ReportDocumentProps {
  queryResults: Record<string, unknown>[];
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
}

export default function ReportDocument({
  queryResults,
  anomalyResult,
  skyViewImage,
  hrDiagramImage,
  metadata,
}: ReportDocumentProps) {
  return (
    <Document>
      <ReportDataPage metadata={metadata} queryResults={queryResults} skyViewImage={skyViewImage} />

      {(hrDiagramImage || anomalyResult) && (
        <ReportAnalysisPage anomalyResult={anomalyResult} hrDiagramImage={hrDiagramImage} />
      )}
    </Document>
  );
}
