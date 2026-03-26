import { Page, View, Text, Image } from "@react-pdf/renderer";
import { styles, formatCellValue } from "./reportStyles";
import type { CatalogRow } from "../../types";

const TABLE_COLUMNS = ["source_id", "ra", "dec", "phot_g_mean_mag", "bp_rp", "parallax"];
const MAX_TABLE_ROWS = 50;

export interface ReportDataPageLabels {
  title: string;
  subtitle: string;
  queryParameters: string;
  catalog: string;
  target: string;
  ra: string;
  dec: string;
  radius: string;
  results: string;
  skyView: string;
  resultsShowing: string;
}

interface ReportDataPageProps {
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
  queryResults: CatalogRow[];
  skyViewImage: string | null;
  labels: ReportDataPageLabels;
}

export default function ReportDataPage({ metadata, queryResults, skyViewImage, labels }: ReportDataPageProps) {
  const tableRows = queryResults.slice(0, MAX_TABLE_ROWS);

  return (
    <Page size="A4" style={styles.page}>
      {/* Header */}
      <View style={styles.header}>
        <View>
          <Text style={styles.headerTitle}>{labels.title}</Text>
          <Text style={styles.headerSub}>{labels.subtitle}</Text>
        </View>
        <View style={{ alignItems: "flex-end" }}>
          <Text style={styles.headerSub}>{metadata.date}</Text>
          {metadata.user && <Text style={styles.headerSub}>{metadata.user}</Text>}
        </View>
      </View>

      {/* Metadata */}
      <Text style={styles.sectionTitle}>{labels.queryParameters}</Text>
      <View style={styles.metadataGrid}>
        {metadata.catalog && (
          <View style={styles.metadataItem}>
            <Text style={styles.metadataLabel}>{labels.catalog}</Text>
            <Text style={styles.metadataValue}>{metadata.catalog}</Text>
          </View>
        )}
        {metadata.target && (
          <View style={styles.metadataItem}>
            <Text style={styles.metadataLabel}>{labels.target}</Text>
            <Text style={styles.metadataValue}>{metadata.target}</Text>
          </View>
        )}
        {metadata.ra != null && (
          <View style={styles.metadataItem}>
            <Text style={styles.metadataLabel}>{labels.ra}</Text>
            <Text style={styles.metadataValue}>{metadata.ra.toFixed(4)}</Text>
          </View>
        )}
        {metadata.dec != null && (
          <View style={styles.metadataItem}>
            <Text style={styles.metadataLabel}>{labels.dec}</Text>
            <Text style={styles.metadataValue}>{metadata.dec.toFixed(4)}</Text>
          </View>
        )}
        {metadata.radius != null && (
          <View style={styles.metadataItem}>
            <Text style={styles.metadataLabel}>{labels.radius}</Text>
            <Text style={styles.metadataValue}>{metadata.radius} deg</Text>
          </View>
        )}
        <View style={styles.metadataItem}>
          <Text style={styles.metadataLabel}>{labels.results}</Text>
          <Text style={styles.metadataValue}>{metadata.resultCount}</Text>
        </View>
      </View>

      {/* Sky View */}
      {skyViewImage && (
        <>
          <Text style={styles.sectionTitle}>{labels.skyView}</Text>
          <Image src={skyViewImage} style={styles.image} />
        </>
      )}

      {/* Data Table */}
      <Text style={styles.sectionTitle}>
        {labels.resultsShowing}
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
  );
}
