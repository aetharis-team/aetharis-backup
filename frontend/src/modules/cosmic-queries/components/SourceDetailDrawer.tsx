import { useMemo, useCallback, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import { useTranslation } from "react-i18next";
import { Badge, Button } from "@/shared/components";
import { useCosmicSelectionStore } from "../store/selectionStore";
import type { SourceAnomalyInfo, AnomalySeverity } from "../types";

interface SourceDetailDrawerProps {
  data: Record<string, unknown>[];
  anomalyMap: Map<string, SourceAnomalyInfo> | null;
}

const COORD_KEYS = ["ra", "dec", "RA", "Dec", "DEC", "_RAJ2000", "_DEJ2000"];
const MAG_PATTERN = /mag|phot_.*_mean/i;
const SKIP_KEYS = new Set(["source_id", "SOURCE_ID", "DESIGNATION", "designation"]);
const SOURCE_ID_KEYS = ["source_id", "SOURCE_ID", "DESIGNATION", "designation"];

const severityVariant: Record<AnomalySeverity, "danger" | "warning" | "success"> = {
  high: "danger",
  medium: "warning",
  low: "success",
};

function findSourceId(row: Record<string, unknown>): string | null {
  for (const key of SOURCE_ID_KEYS) {
    if (row[key] != null) return String(row[key]);
  }
  return null;
}

export default function SourceDetailDrawer({ data, anomalyMap }: SourceDetailDrawerProps) {
  const { t } = useTranslation("modules");
  const focusedSourceId = useCosmicSelectionStore((s) => s.focusedSourceId);
  const focusSource = useCosmicSelectionStore((s) => s.focusSource);

  const source = useMemo(() => {
    if (!focusedSourceId) return null;
    return data.find((row) => findSourceId(row) === focusedSourceId) ?? null;
  }, [data, focusedSourceId]);

  const anomalyInfo = useMemo(() => {
    if (!focusedSourceId || !anomalyMap) return null;
    return anomalyMap.get(focusedSourceId) ?? null;
  }, [focusedSourceId, anomalyMap]);

  const handleClose = useCallback(() => {
    focusSource(null);
  }, [focusSource]);

  // Close on Escape
  useEffect(() => {
    if (!focusedSourceId) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") focusSource(null);
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [focusedSourceId, focusSource]);

  const { coords, magnitudes, other } = useMemo(() => {
    if (!source) return { coords: [] as [string, unknown][], magnitudes: [] as [string, unknown][], other: [] as [string, unknown][] };
    const c: [string, unknown][] = [];
    const m: [string, unknown][] = [];
    const o: [string, unknown][] = [];
    for (const [key, val] of Object.entries(source)) {
      if (SKIP_KEYS.has(key) || val == null) continue;
      if (COORD_KEYS.includes(key)) c.push([key, val]);
      else if (MAG_PATTERN.test(key)) m.push([key, val]);
      else o.push([key, val]);
    }
    return { coords: c, magnitudes: m, other: o };
  }, [source]);

  return (
    <AnimatePresence>
      {focusedSourceId && source && (
        <>
          {/* Backdrop */}
          <motion.div
            key="drawer-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
            className="fixed inset-0 z-40 bg-black/30"
            onClick={handleClose}
          />

          {/* Drawer */}
          <motion.div
            key="drawer-panel"
            initial={{ x: -350 }}
            animate={{ x: 0 }}
            exit={{ x: -350 }}
            transition={{ duration: 0.2, ease: "easeOut" }}
            className="fixed left-0 top-0 z-50 h-full w-[350px] overflow-y-auto border-r border-graphite bg-slate p-4 shadow-lg"
          >
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-text-primary">{t("cosmicQueries.sourceDetail.title")}</h3>
              <Button variant="ghost" size="sm" onClick={handleClose}>X</Button>
            </div>

            <p className="mb-3 truncate font-data text-xs text-text-secondary">{focusedSourceId}</p>

            {anomalyInfo && anomalyInfo.anomaly_count > 0 && (
              <div className="mb-3 flex items-center gap-2">
                <Badge variant={severityVariant[anomalyInfo.severity]} size="sm">
                  {anomalyInfo.anomaly_count} {t("cosmicQueries.sourceDetail.anomalies")}
                </Badge>
                <span className="font-data text-xs text-text-tertiary">
                  score {anomalyInfo.score.toFixed(2)}
                </span>
              </div>
            )}

            {coords.length > 0 && (
              <Section title={t("cosmicQueries.sourceDetail.coordinates")}>
                {coords.map(([k, v]) => <DataRow key={k} label={k} value={v} />)}
              </Section>
            )}

            {magnitudes.length > 0 && (
              <Section title={t("cosmicQueries.sourceDetail.magnitudes")}>
                {magnitudes.map(([k, v]) => <DataRow key={k} label={k} value={v} />)}
              </Section>
            )}

            {other.length > 0 && (
              <Section title={t("cosmicQueries.sourceDetail.otherFields")}>
                {other.slice(0, 20).map(([k, v]) => <DataRow key={k} label={k} value={v} />)}
                {other.length > 20 && (
                  <p className="text-xs text-text-tertiary">+{other.length - 20} {t("cosmicQueries.sourceDetail.moreFields")}</p>
                )}
              </Section>
            )}
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="mb-3">
      <p className="mb-1 text-xs font-medium text-text-secondary">{title}</p>
      <div className="space-y-0.5">{children}</div>
    </div>
  );
}

function DataRow({ label, value }: { label: string; value: unknown }) {
  const display = typeof value === "number" ? value.toPrecision(6) : String(value);
  return (
    <div className="flex justify-between gap-2 text-xs">
      <span className="truncate text-text-tertiary">{label}</span>
      <span className="shrink-0 font-data text-text-primary">{display}</span>
    </div>
  );
}
