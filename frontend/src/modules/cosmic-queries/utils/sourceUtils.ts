/** Column names used across astronomical catalogs to identify individual sources. */
export const SOURCE_ID_KEYS = ["source_id", "SOURCE_ID", "DESIGNATION", "designation"];

/**
 * Extract the source identifier from a catalog row by trying known column names.
 * Returns null if none of the known keys are present.
 */
export function findSourceId(row: Record<string, unknown>): string | null {
  for (const key of SOURCE_ID_KEYS) {
    if (row[key] != null) return String(row[key]);
  }
  return null;
}
