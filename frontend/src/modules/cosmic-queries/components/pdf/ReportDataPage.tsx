import { Page, View, Text, Image } from "@react-pdf/renderer";
import { styles, formatCellValue } from "./reportStyles";

const TABLE_COLUMNS = ["source_id", "ra", "dec", "phot_g_mean_mag", "bp_rp", "parallax"];
const MAX_TABLE_ROWS = 50;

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
  queryResults: Record<string, unknown>[];
  skyViewImage: string | null;
}

export default function ReportDataPage({ metadata, queryResults, skyViewImage }: ReportDataPageProps) {
  const tableRows = queryResults.slice(0, MAX_TABLE_ROWS);

  return (
    <Page size="A4" style={styles.page}>
      {/* Header */}
      <View style={styles.header}>
        <View>
          {/* TODO:i18n */}
          <Text style={styles.headerTitle}>AETHARIS</Text>
          {/* TODO:i18n */}
          <Text style={styles.headerSub}>Cosmic Queries Report</Text>
        </View>
        <View style={{ alignItems: "flex-end" }}>
          <Text style={styles.headerSub}>{metadata.date}</Text>
          {metadata.user && <Text style={styles.headerSub}>{metadata.user}</Text>}
        </View>
      </View>

      {/* Metadata */}
      {/* TODO:i18n */}
      <Text style={styles.sectionTitle}>Query Parameters</Text>
      <View style={styles.metadataGrid}>
        {metadata.catalog && (
          <View style={styles.metadataItem}>
            {/* TODO:i18n */}
            <Text style={styles.metadataLabel}>Catalog:</Text>
            <Text style={styles.metadataValue}>{metadata.catalog}</Text>
          </View>
        )}
        {metadata.target && (
          <View style={styles.metadataItem}>
            {/* TODO:i18n */}
            <Text style={styles.metadataLabel}>Target:</Text>
            <Text style={styles.metadataValue}>{metadata.target}</Text>
          </View>
        )}
        {metadata.ra != null && (
          <View style={styles.metadataItem}>
            {/* TODO:i18n */}
            <Text style={styles.metadataLabel}>RA:</Text>
            <Text style={styles.metadataValue}>{metadata.ra.toFixed(4)}</Text>
          </View>
        )}
        {metadata.dec != null && (
          <View style={styles.metadataItem}>
            {/* TODO:i18n */}
            <Text style={styles.metadataLabel}>Dec:</Text>
            <Text style={styles.metadataValue}>{metadata.dec.toFixed(4)}</Text>
          </View>
        )}
        {metadata.radius != null && (
          <View style={styles.metadataItem}>
            {/* TODO:i18n */}
            <Text style={styles.metadataLabel}>Radius:</Text>
            <Text style={styles.metadataValue}>{metadata.radius} deg</Text>
          </View>
        )}
        <View style={styles.metadataItem}>
          {/* TODO:i18n */}
          <Text style={styles.metadataLabel}>Results:</Text>
          <Text style={styles.metadataValue}>{metadata.resultCount}</Text>
        </View>
      </View>

      {/* Sky View */}
      {skyViewImage && (
        <>
          {/* TODO:i18n */}
          <Text style={styles.sectionTitle}>Sky View</Text>
          <Image src={skyViewImage} style={styles.image} />
        </>
      )}

      {/* Data Table */}
      {/* TODO:i18n */}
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
  );
}
