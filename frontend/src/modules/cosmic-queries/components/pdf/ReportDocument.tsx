import { Document, Page, View, Text, Image, StyleSheet } from "@react-pdf/renderer";
import type { AnomalyResponse } from "../../types";

// Dark theme tokens matching the app
const colors = {
  void: "#0a0a0f",
  obsidian: "#12121a",
  slate: "#1a1a2e",
  graphite: "#2a2a3e",
  textPrimary: "#e8e6e3",
  textSecondary: "#8b8b8b",
  stellar: "#4a9eff",
  flare: "#f85149",
  aurora: "#3fb950",
};

const styles = StyleSheet.create({
  page: {
    backgroundColor: colors.void,
    color: colors.textPrimary,
    padding: 40,
    fontSize: 10,
    fontFamily: "Helvetica",
  },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    marginBottom: 20,
    borderBottom: `1 solid ${colors.graphite}`,
    paddingBottom: 10,
  },
  headerTitle: {
    fontSize: 18,
    color: colors.stellar,
    fontFamily: "Helvetica-Bold",
  },
  headerSub: {
    fontSize: 8,
    color: colors.textSecondary,
  },
  sectionTitle: {
    fontSize: 12,
    color: colors.stellar,
    fontFamily: "Helvetica-Bold",
    marginBottom: 8,
    marginTop: 16,
  },
  metadataGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 4,
  },
  metadataItem: {
    width: "48%",
    flexDirection: "row",
    marginBottom: 4,
  },
  metadataLabel: {
    color: colors.textSecondary,
    width: 80,
  },
  metadataValue: {
    color: colors.textPrimary,
  },
  image: {
    width: "100%",
    maxHeight: 200,
    objectFit: "contain",
    marginVertical: 8,
    borderRadius: 4,
  },
  table: {
    marginTop: 8,
  },
  tableHeader: {
    flexDirection: "row",
    backgroundColor: colors.slate,
    padding: 4,
    borderBottom: `1 solid ${colors.graphite}`,
  },
  tableHeaderCell: {
    flex: 1,
    fontSize: 8,
    color: colors.stellar,
    fontFamily: "Helvetica-Bold",
  },
  tableRow: {
    flexDirection: "row",
    padding: 4,
    borderBottom: `0.5 solid ${colors.graphite}`,
  },
  tableRowAlt: {
    flexDirection: "row",
    padding: 4,
    backgroundColor: colors.obsidian,
    borderBottom: `0.5 solid ${colors.graphite}`,
  },
  tableCell: {
    flex: 1,
    fontSize: 7,
    color: colors.textPrimary,
  },
  anomalyItem: {
    marginBottom: 6,
    padding: 6,
    backgroundColor: colors.obsidian,
    borderRadius: 3,
    borderLeft: `2 solid ${colors.flare}`,
  },
  anomalySummary: {
    flexDirection: "row",
    gap: 16,
    marginBottom: 8,
  },
  anomalyStat: {
    alignItems: "center",
  },
  anomalyStatValue: {
    fontSize: 14,
    color: colors.textPrimary,
    fontFamily: "Helvetica-Bold",
  },
  anomalyStatLabel: {
    fontSize: 7,
    color: colors.textSecondary,
  },
  footer: {
    position: "absolute",
    bottom: 20,
    left: 40,
    right: 40,
    flexDirection: "row",
    justifyContent: "space-between",
    fontSize: 7,
    color: colors.textSecondary,
    borderTop: `0.5 solid ${colors.graphite}`,
    paddingTop: 6,
  },
});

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

// Display columns for the table
const TABLE_COLUMNS = ["source_id", "ra", "dec", "phot_g_mean_mag", "bp_rp", "parallax"];
const MAX_TABLE_ROWS = 50;

export default function ReportDocument({
  queryResults,
  anomalyResult,
  skyViewImage,
  hrDiagramImage,
  metadata,
}: ReportDocumentProps) {
  const tableRows = queryResults.slice(0, MAX_TABLE_ROWS);

  return (
    <Document>
      <Page size="A4" style={styles.page}>
        {/* Header */}
        <View style={styles.header}>
          <View>
            <Text style={styles.headerTitle}>AETHARIS</Text>
            <Text style={styles.headerSub}>Cosmic Queries Report</Text>
          </View>
          <View style={{ alignItems: "flex-end" }}>
            <Text style={styles.headerSub}>{metadata.date}</Text>
            {metadata.user && <Text style={styles.headerSub}>{metadata.user}</Text>}
          </View>
        </View>

        {/* Metadata */}
        <Text style={styles.sectionTitle}>Query Parameters</Text>
        <View style={styles.metadataGrid}>
          {metadata.catalog && (
            <View style={styles.metadataItem}>
              <Text style={styles.metadataLabel}>Catalog:</Text>
              <Text style={styles.metadataValue}>{metadata.catalog}</Text>
            </View>
          )}
          {metadata.target && (
            <View style={styles.metadataItem}>
              <Text style={styles.metadataLabel}>Target:</Text>
              <Text style={styles.metadataValue}>{metadata.target}</Text>
            </View>
          )}
          {metadata.ra != null && (
            <View style={styles.metadataItem}>
              <Text style={styles.metadataLabel}>RA:</Text>
              <Text style={styles.metadataValue}>{metadata.ra.toFixed(4)}</Text>
            </View>
          )}
          {metadata.dec != null && (
            <View style={styles.metadataItem}>
              <Text style={styles.metadataLabel}>Dec:</Text>
              <Text style={styles.metadataValue}>{metadata.dec.toFixed(4)}</Text>
            </View>
          )}
          {metadata.radius != null && (
            <View style={styles.metadataItem}>
              <Text style={styles.metadataLabel}>Radius:</Text>
              <Text style={styles.metadataValue}>{metadata.radius} deg</Text>
            </View>
          )}
          <View style={styles.metadataItem}>
            <Text style={styles.metadataLabel}>Results:</Text>
            <Text style={styles.metadataValue}>{metadata.resultCount}</Text>
          </View>
        </View>

        {/* Sky View */}
        {skyViewImage && (
          <>
            <Text style={styles.sectionTitle}>Sky View</Text>
            <Image src={skyViewImage} style={styles.image} />
          </>
        )}

        {/* Data Table */}
        <Text style={styles.sectionTitle}>
          Results (showing {Math.min(tableRows.length, MAX_TABLE_ROWS)} of {queryResults.length})
        </Text>
        <View style={styles.table}>
          <View style={styles.tableHeader}>
            {TABLE_COLUMNS.map((col) => (
              <Text key={col} style={styles.tableHeaderCell}>
                {col}
              </Text>
            ))}
          </View>
          {tableRows.map((row, i) => (
            <View key={i} style={i % 2 === 0 ? styles.tableRow : styles.tableRowAlt}>
              {TABLE_COLUMNS.map((col) => (
                <Text key={col} style={styles.tableCell}>
                  {formatCellValue(row[col])}
                </Text>
              ))}
            </View>
          ))}
        </View>
      </Page>

      {/* Page 2: HR Diagram + Anomalies */}
      {(hrDiagramImage || anomalyResult) && (
        <Page size="A4" style={styles.page}>
          {/* HR Diagram */}
          {hrDiagramImage && (
            <>
              <Text style={styles.sectionTitle}>HR Diagram</Text>
              <Image src={hrDiagramImage} style={styles.image} />
            </>
          )}

          {/* Anomalies */}
          {anomalyResult && anomalyResult.success && (
            <>
              <Text style={styles.sectionTitle}>Anomaly Analysis</Text>
              <View style={styles.anomalySummary}>
                <View style={styles.anomalyStat}>
                  <Text style={styles.anomalyStatValue}>{anomalyResult.total_sources}</Text>
                  <Text style={styles.anomalyStatLabel}>Total Sources</Text>
                </View>
                <View style={styles.anomalyStat}>
                  <Text style={styles.anomalyStatValue}>{anomalyResult.sources_with_anomalies}</Text>
                  <Text style={styles.anomalyStatLabel}>With Anomalies</Text>
                </View>
                <View style={styles.anomalyStat}>
                  <Text style={styles.anomalyStatValue}>{anomalyResult.anomaly_rate.toFixed(1)}%</Text>
                  <Text style={styles.anomalyStatLabel}>Anomaly Rate</Text>
                </View>
              </View>

              {/* By type */}
              {Object.entries(anomalyResult.by_type).length > 0 && (
                <View style={{ marginBottom: 8 }}>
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
            <Text>Aetharis v1.0.0</Text>
            <Text render={({ pageNumber, totalPages }) => `${pageNumber}/${totalPages}`} />
          </View>
        </Page>
      )}
    </Document>
  );
}

function formatCellValue(value: unknown): string {
  if (value == null || value === "") return "--";
  if (typeof value === "number") {
    return Number.isInteger(value) ? String(value) : value.toFixed(4);
  }
  return String(value);
}
