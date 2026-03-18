import { Page, View, Text, Image } from "@react-pdf/renderer";
import type { AnomalyResponse } from "../../types";
import { colors, styles } from "./reportStyles";

interface ReportAnalysisPageProps {
  anomalyResult: AnomalyResponse | null;
  hrDiagramImage: string | null;
}

export default function ReportAnalysisPage({ anomalyResult, hrDiagramImage }: ReportAnalysisPageProps) {
  return (
    <Page size="A4" style={styles.page}>
      {/* HR Diagram */}
      {hrDiagramImage && (
        <>
          {/* TODO:i18n */}
          <Text style={styles.sectionTitle}>HR Diagram</Text>
          <Image src={hrDiagramImage} style={styles.image} />
        </>
      )}

      {/* Anomalies */}
      {anomalyResult && anomalyResult.success && (
        <>
          {/* TODO:i18n */}
          <Text style={styles.sectionTitle}>Anomaly Analysis</Text>
          <View style={styles.anomalySummary}>
            <View style={styles.anomalyStat}>
              <Text style={styles.anomalyStatValue}>{anomalyResult.total_sources}</Text>
              {/* TODO:i18n */}
              <Text style={styles.anomalyStatLabel}>Total Sources</Text>
            </View>
            <View style={styles.anomalyStat}>
              <Text style={styles.anomalyStatValue}>{anomalyResult.sources_with_anomalies}</Text>
              {/* TODO:i18n */}
              <Text style={styles.anomalyStatLabel}>With Anomalies</Text>
            </View>
            <View style={styles.anomalyStat}>
              <Text style={styles.anomalyStatValue}>{anomalyResult.anomaly_rate.toFixed(1)}%</Text>
              {/* TODO:i18n */}
              <Text style={styles.anomalyStatLabel}>Anomaly Rate</Text>
            </View>
          </View>

          {/* By type */}
          {Object.entries(anomalyResult.by_type).length > 0 && (
            <View style={{ marginBottom: 8 }}>
              {/* TODO:i18n */}
              <Text style={{ fontSize: 9, color: colors.textSecondary, marginBottom: 4 }}>By type:</Text>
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
                  Source: {String(a.source_id ?? "?")} | Score: {String(a.score ?? "?")}
                </Text>
              </View>
            );
          })}
        </>
      )}

      {/* Footer */}
      <View style={styles.footer}>
{/* TODO:i18n */}
        <Text>Aetharis v1.0.0</Text>
        <Text render={({ pageNumber, totalPages }) => `${pageNumber}/${totalPages}`} />
      </View>
    </Page>
  );
}
