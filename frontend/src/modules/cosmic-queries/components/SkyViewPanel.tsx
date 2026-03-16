import { useState, useRef, useCallback, useEffect, lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import { motion, AnimatePresence } from "motion/react";
import { LoadingSpinner } from "@/shared/components";
import type { AladinSourceData, SourceAnomalyInfo, SurveyId, ProjectionId } from "../types";

const AladinViewer = lazy(() => import("./AladinViewer"));

const STORAGE_KEY = "aetharis:skyview";
const DEFAULT_HEIGHT = 350;
const MIN_HEIGHT = 200;
const MAX_HEIGHT = 600;

interface StoredState {
  isOpen: boolean;
  height: number;
}

function loadStoredState(): StoredState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<StoredState>;
      return {
        isOpen: typeof parsed.isOpen === "boolean" ? parsed.isOpen : false,
        height: typeof parsed.height === "number"
          ? Math.min(MAX_HEIGHT, Math.max(MIN_HEIGHT, parsed.height))
          : DEFAULT_HEIGHT,
      };
    }
  } catch { /* localStorage may be unavailable (private browsing, storage quota full) — panel state falls back to defaults */ }
  return { isOpen: false, height: DEFAULT_HEIGHT };
}

function saveStoredState(state: StoredState) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch { /* localStorage may be unavailable (private browsing, storage quota full) — state not persisted, harmless */ }
}

interface SkyViewPanelProps {
  ra: number;
  dec: number;
  sources: AladinSourceData[];
  anomalyMap: Map<string, SourceAnomalyInfo> | null;
  selectedSourceId: string | null;
  onSourceClick: (sourceId: string | null) => void;
  onPositionChange?: (ra: number, dec: number, fov: number) => void;
}

export default function SkyViewPanel({
  ra,
  dec,
  sources,
  anomalyMap,
  selectedSourceId,
  onSourceClick,
  onPositionChange,
}: SkyViewPanelProps) {
  const { t } = useTranslation("modules");
  const [isOpen, setIsOpen] = useState(() => loadStoredState().isOpen);
  const [height, setHeight] = useState(() => loadStoredState().height);
  const [survey, setSurvey] = useState<SurveyId>("P/DSS2/color");
  const [projection, setProjection] = useState<ProjectionId>("SIN");
  const [showGrid, setShowGrid] = useState(false);
  const [showAnomaliesOnly, setShowAnomaliesOnly] = useState(false);
  const [hasOpened, setHasOpened] = useState(false);
  const [viewerPosition, setViewerPosition] = useState({ ra, dec, fov: 0.5 });

  const dragRef = useRef<{ startY: number; startHeight: number } | null>(null);

  // Track if panel has ever been opened (for lazy loading)
  useEffect(() => {
    if (isOpen && !hasOpened) {
      setHasOpened(true);
    }
  }, [isOpen, hasOpened]);

  // Persist open/height state
  useEffect(() => {
    saveStoredState({ isOpen, height });
  }, [isOpen, height]);

  const handleToggle = useCallback(() => {
    setIsOpen((prev) => !prev);
  }, []);

  // Resize drag handlers
  const handleDragStart = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      dragRef.current = { startY: e.clientY, startHeight: height };

      const handleDragMove = (moveEvent: MouseEvent) => {
        if (!dragRef.current) return;
        const delta = moveEvent.clientY - dragRef.current.startY;
        const newHeight = Math.min(MAX_HEIGHT, Math.max(MIN_HEIGHT, dragRef.current.startHeight + delta));
        setHeight(newHeight);
      };

      const handleDragEnd = () => {
        dragRef.current = null;
        document.removeEventListener("mousemove", handleDragMove);
        document.removeEventListener("mouseup", handleDragEnd);
      };

      document.addEventListener("mousemove", handleDragMove);
      document.addEventListener("mouseup", handleDragEnd);
    },
    [height],
  );

  const handleDragDoubleClick = useCallback(() => {
    setHeight(DEFAULT_HEIGHT);
  }, []);

  const handlePositionChange = useCallback(
    (newRa: number, newDec: number, newFov: number) => {
      setViewerPosition({ ra: newRa, dec: newDec, fov: newFov });
      onPositionChange?.(newRa, newDec, newFov);
    },
    [onPositionChange],
  );

  const sourceCount = showAnomaliesOnly
    ? sources.filter((s) => anomalyMap?.has(s.source_id)).length
    : sources.length;

  return (
    <div className="mb-4">
      {/* Toggle header */}
      <button
        onClick={handleToggle}
        className="flex w-full items-center gap-2 rounded-t border border-graphite bg-slate px-3 py-2 text-left text-sm font-medium text-text-primary hover:bg-slate/80"
        aria-expanded={isOpen}
      >
        <span
          className={`inline-block transition-transform duration-200 ${isOpen ? "rotate-90" : "rotate-0"}`}
        >
          {"\u25B6"}
        </span>
        {t("cosmicQueries.skyView.title")}
      </button>

      {/* Collapsible content */}
      <AnimatePresence initial={false}>
        {isOpen && (
          <motion.div
            key="skyview-panel"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2, ease: "easeInOut" }}
            className="overflow-hidden border-x border-graphite"
          >
            <div style={{ height }} className="relative flex flex-col">
              {/* Controls overlay (top) */}
              <div className="absolute top-0 right-0 left-0 z-10 flex items-center gap-2 px-3 py-1.5 backdrop-blur-sm bg-obsidian/80">
                <select
                  value={survey}
                  onChange={(e) => setSurvey(e.target.value as SurveyId)}
                  className="rounded border border-graphite bg-obsidian px-1.5 py-0.5 text-xs text-text-primary focus:border-stellar focus:outline-none"
                  aria-label={t("cosmicQueries.skyView.surveyLabel")}
                >
                  <option value="P/DSS2/color">DSS2</option>
                  <option value="P/2MASS/color">2MASS</option>
                  <option value="P/allWISE/color">AllWISE</option>
                  <option value="P/SDSS9/color">SDSS9</option>
                  <option value="P/PanSTARRS/DR1/color-z-zg-g">Pan-STARRS</option>
                </select>
                <select
                  value={projection}
                  onChange={(e) => setProjection(e.target.value as ProjectionId)}
                  className="rounded border border-graphite bg-obsidian px-1.5 py-0.5 text-xs text-text-primary focus:border-stellar focus:outline-none"
                  aria-label={t("cosmicQueries.skyView.projectionLabel")}
                >
                  <option value="SIN">SIN</option>
                  <option value="TAN">TAN</option>
                  <option value="AIT">Aitoff</option>
                  <option value="MOL">Mollweide</option>
                  <option value="MER">Mercator</option>
                </select>
                <label className="flex items-center gap-1 text-xs text-text-secondary cursor-pointer">
                  <input
                    type="checkbox"
                    checked={showGrid}
                    onChange={(e) => setShowGrid(e.target.checked)}
                    className="accent-stellar"
                  />
                  {t("cosmicQueries.skyView.grid")}
                </label>
              </div>

              {/* Viewer */}
              <div className="flex-1 min-h-0">
                {hasOpened && (
                  <Suspense
                    fallback={
                      <div className="flex h-full items-center justify-center bg-obsidian">
                        <LoadingSpinner size="lg" />
                      </div>
                    }
                  >
                    <AladinViewer
                      ra={ra}
                      dec={dec}
                      survey={survey}
                      projection={projection}
                      showGrid={showGrid}
                      sources={sources}
                      anomalyMap={anomalyMap}
                      selectedSourceId={selectedSourceId}
                      showAnomaliesOnly={showAnomaliesOnly}
                      onSourceClick={onSourceClick}
                      onPositionChange={handlePositionChange}
                    />
                  </Suspense>
                )}
              </div>

              {/* Status bar overlay (bottom) */}
              <div className="absolute bottom-0 right-0 left-0 z-10 flex items-center justify-between px-3 py-1 text-xs text-text-tertiary backdrop-blur-sm bg-obsidian/80">
                <span>
                  RA {viewerPosition.ra.toFixed(3)} Dec {viewerPosition.dec.toFixed(3)}
                </span>
                <span>
                  {t("cosmicQueries.skyView.fov")} {viewerPosition.fov.toFixed(2)}d | {sourceCount} {t("cosmicQueries.skyView.sources")}
                </span>
              </div>
            </div>

            {/* Filter checkboxes */}
            <div className="flex items-center gap-4 border-t border-graphite bg-slate px-3 py-1.5 text-xs text-text-secondary">
              <label className="flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={!showAnomaliesOnly}
                  onChange={() => setShowAnomaliesOnly(false)}
                  className="accent-stellar"
                />
                {t("cosmicQueries.skyView.showAll")}
              </label>
              <label className="flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={showAnomaliesOnly}
                  onChange={() => setShowAnomaliesOnly(true)}
                  className="accent-stellar"
                />
                {t("cosmicQueries.skyView.anomaliesOnly")}
              </label>
            </div>

            {/* Drag handle */}
            <div
              role="separator"
              aria-orientation="horizontal"
              aria-label="Resize sky view"
              className="flex h-5 cursor-row-resize items-center justify-center border-x border-b border-graphite bg-slate hover:bg-graphite/50"
              onMouseDown={handleDragStart}
              onDoubleClick={handleDragDoubleClick}
            >
              <div className="h-0.5 w-8 rounded-full bg-text-tertiary" />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
