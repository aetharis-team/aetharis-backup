import { Page, View, Text, Image } from "@react-pdf/renderer";
import type { AnomalyResponse } from "@/api/types";
import { colors, styles } from "./reportStyles";

export interface ReportAnalysisPageLabels {
  hrDiagram: string;
  anomalyAnalysis: string;
  totalSources: string;
  withAnomalies: string;
  anomalyRate: string;
  byType: string;
  source: string;
  score: string;
  footer: string;
}

interface ReportAnalysisPageProps {
  anomalyResult: AnomalyResponse | null;
  hrDiagramImage: string | null;
  labels: ReportAnalysisPageLabels;
}

export default function ReportAnalysisPage({ anomalyResult, hrDiagramImage, labels }: ReportAnalysisPageProps) {
  return (
    <Page size="A4" style={styles.page}>
      {/* HR Diagram */}
      {hrDiagramImage && (
        <>
          <Text style={styles.sectionTitle}>{labels.hrDiagram}</Text>
          <Image src={hrDiagramImage} style={styles.image} />
        </>
      )}

      {/* Anomalies */}
      {anomalyResult && anomalyResult.success && (
        <>
          <Text style={styles.sectionTitle}>{labels.anomalyAnalysis}</Text>
          <View style={styles.anomalySummary}>
            <View style={styles.anomalyStat}>
              <Text style={styles.anomalyStatValue}>{anomalyResult.total_sources}</Text>
              <Text style={styles.anomalyStatLabel}>{labels.totalSources}</Text>
            </View>
            <View style={styles.anomalyStat}>
              <Text style={styles.anomalyStatValue}>{anomalyResult.sources_with_anomalies}</Text>
              <Text style={styles.anomalyStatLabel}>{labels.withAnomalies}</Text>
            </View>
            <View style={styles.anomalyStat}>
              <Text style={styles.anomalyStatValue}>{anomalyResult.anomaly_rate.toFixed(1)}%</Text>
              <Text style={styles.anomalyStatLabel}>{labels.anomalyRate}</Text>
            </View>
          </View>

          {/* By type */}
          {Object.entries(anomalyResult.by_type).length > 0 && (
            <View style={{ marginBottom: 8 }}>
              <Text style={{ fontSize: 9, color: colors.textSecondary, marginBottom: 4 }}>{labels.byType}</Text>
              {Object.entries(anomalyResult.by_type).map(([type, count]) => (
                <Text key={type} style={{ fontSize: 8, color: colors.textPrimary, marginLeft: 8 }}>
                  {type}: {count}
                </Text>
              ))}
            </View>
          )}

          {/* Top anomalies */}
          {anomalyResult.top_anomalies.slice(0, 5).map((anomaly, i) => {
            const a = anomaly as Record<string, unknown>;
            return (
              <View key={i} style={styles.anomalyItem}>
                <Text style={{ fontSize: 8, color: colors.textPrimary }}>
                  {labels.source} {String(a.source_id ?? "?")} | {labels.score} {String(a.score ?? "?")}
                </Text>
              </View>
            );
          })}
        </>
      )}

      {/* Footer */}
      <View style={styles.footer}>
        <Text>{labels.footer}</Text>
        <Text render={({ pageNumber, totalPages }) => `${pageNumber}/${totalPages}`} />
      </View>
    </Page>
  );
}
