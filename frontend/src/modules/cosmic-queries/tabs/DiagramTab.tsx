import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { useCosmicSelectionStore } from "../store/selectionStore";
import ExploreDiagramPanel from "../components/ExploreDiagramPanel";
import type { QueryResponse, AnomalyResponse } from "@/api/types";

const SOURCE_ID_KEYS = ["source_id", "SOURCE_ID", "DESIGNATION", "designation"];

function findSourceId(row: Record<string, unknown>): string | null {
  for (const key of SOURCE_ID_KEYS) {
    if (row[key] != null) return String(row[key]);
  }
  return null;
}

interface DiagramTabProps {
  searchResults: QueryResponse | null;
  crossmatchResults: QueryResponse | null;
  anomalyResult: AnomalyResponse | null;
}

export default function DiagramTab({ searchResults, crossmatchResults, anomalyResult }: DiagramTabProps) {
  const { t } = useTranslation("modules");
  const focusedSourceId = useCosmicSelectionStore((s) => s.focusedSourceId);
  const focusSource = useCosmicSelectionStore((s) => s.focusSource);

  const queryResults = crossmatchResults ?? searchResults;

  // Build source list for the picker
  const sources = useMemo(() => {
    if (!queryResults?.data?.length) return [];
    const result: { id: string; label: string }[] = [];
    for (const row of queryResults.data) {
      const id = findSourceId(row);
      if (!id) continue;
      const designation = row.DESIGNATION ?? row.designation;
      const label = designation ? `${id} (${String(designation)})` : id;
      result.push({ id, label });
    }
    return result;
  }, [queryResults]);

  // Empty state: no data at all
  if (!queryResults || queryResults.data.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-16 text-text-secondary">
        <span className="text-4xl">[ ]</span>
        <p>{t("cosmicQueries.diagram.empty")}</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Source picker */}
      {sources.length > 0 && (
        <div className="flex items-center gap-3">
          <label htmlFor="diagram-source-picker" className="text-xs font-medium text-text-secondary">
            {t("cosmicQueries.diagrams.sourceLabel")}
          </label>
          <select
            id="diagram-source-picker"
            value={focusedSourceId ?? ""}
            onChange={(e) => focusSource(e.target.value || null)}
            className="rounded border border-graphite bg-obsidian px-2 py-1 text-xs text-text-primary"
          >
            <option value="">{t("cosmicQueries.diagrams.selectSource")}</option>
            {sources.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
          {focusedSourceId && (
            <span className="text-xs text-text-tertiary">
              {t("cosmicQueries.diagrams.focused", { id: focusedSourceId })}
            </span>
          )}
        </div>
      )}

      {/* Diagrams panel (all sub-types: HR, ColourColour, Histogram, SED) */}
      <ExploreDiagramPanel
        searchResults={searchResults}
        crossmatchResults={crossmatchResults}
        anomalyResult={anomalyResult}
      />
    </div>
  );
}
