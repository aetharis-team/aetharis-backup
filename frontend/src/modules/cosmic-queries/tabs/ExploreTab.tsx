import { useTranslation } from "react-i18next";
import ExploreLeftPanel from "../components/ExploreLeftPanel";
import ExploreDiagramPanel from "../components/ExploreDiagramPanel";
import SelectionIndicator from "../components/SelectionIndicator";
import { useHorizontalResize } from "../hooks/useHorizontalResize";
import type { QueryResponse, AnomalyResponse } from "@/api/types";
import type { CatalogRow, ExportQueryContext } from "../types";

interface ExploreTabProps {
  searchResults: QueryResponse | null;
  crossmatchResults: QueryResponse | null;
  anomalyResult: AnomalyResponse | null;
  onDetectAnomalies: (data: CatalogRow[]) => void;
  exportContext?: ExportQueryContext | null;
}

const STACK_BREAKPOINT = 1200;

export default function ExploreTab({
  searchResults,
  crossmatchResults,
  anomalyResult,
  onDetectAnomalies,
  exportContext,
}: ExploreTabProps) {
  const { t } = useTranslation("modules");
  const { leftPercent, handleDragStart, handleDragDoubleClick } = useHorizontalResize({
    storageKey: "aetharis:explore-split",
    defaultLeftPercent: 50,
    minLeftPx: 360,
    minRightPx: 360,
  });

  const queryResults = crossmatchResults ?? searchResults;
  const totalCount = queryResults?.data?.length ?? 0;

  // Empty state
  if (!queryResults) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-16 text-text-secondary">
        <span className="text-4xl">[ ]</span>
        <p>{t("cosmicQueries.results.empty")}</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* Selection indicator (cross-tab) */}
      <SelectionIndicator totalCount={totalCount} />

      {/* Split view container */}
      <div
        className="flex gap-0"
        style={{ minHeight: "600px" }}
      >
        {/* Left panel */}
        <div
          className="min-w-[360px] overflow-hidden"
          style={{ width: `${leftPercent}%` }}
        >
          <ExploreLeftPanel
            searchResults={searchResults}
            crossmatchResults={crossmatchResults}
            anomalyResult={anomalyResult}
            onDetectAnomalies={onDetectAnomalies}
            exportContext={exportContext}
          />
        </div>

        {/* Divider */}
        <div
          role="separator"
          aria-orientation="vertical"
          aria-label="Resize panels"
          className="flex w-2 cursor-col-resize items-center justify-center hover:bg-graphite/50"
          onMouseDown={handleDragStart}
          onDoubleClick={handleDragDoubleClick}
        >
          <div className="h-8 w-0.5 rounded-full bg-text-tertiary" />
        </div>

        {/* Right panel */}
        <div
          className="min-w-[360px] flex-1 overflow-hidden"
        >
          <ExploreDiagramPanel
            searchResults={searchResults}
            crossmatchResults={crossmatchResults}
            anomalyResult={anomalyResult}
          />
        </div>
      </div>

      {/* Responsive: CSS handles stacking below 1200px via container query or media query */}
      <style>{`
        @media (max-width: ${STACK_BREAKPOINT}px) {
          .flex[style*="min-height: 600px"] {
            flex-direction: column !important;
          }
          .flex[style*="min-height: 600px"] > div[role="separator"] {
            display: none;
          }
          .flex[style*="min-height: 600px"] > div {
            width: 100% !important;
            min-height: 400px;
          }
        }
      `}</style>
    </div>
  );
}
