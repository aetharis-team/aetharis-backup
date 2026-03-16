import { StyleSheet } from "@react-pdf/renderer";

export const colors = {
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

export const styles = StyleSheet.create({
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

export function formatCellValue(value: unknown): string {
  if (value == null || value === "") return "--";
  if (typeof value === "number") {
    return Number.isInteger(value) ? String(value) : value.toFixed(4);
  }
  return String(value);
}
