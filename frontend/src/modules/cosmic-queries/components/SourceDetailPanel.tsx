import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { Badge, Button } from "@/shared/components";
import type { SourceAnomalyInfo, AnomalySeverity } from "../types";

interface SourceDetailPanelProps {
  source: Record<string, unknown> | null;
  sourceId: string | null;
  anomalyInfo?: SourceAnomalyInfo | null;
  onClose: () => void;
}

const COORD_KEYS = ["ra", "dec", "RA", "Dec", "DEC", "_RAJ2000", "_DEJ2000"];
const MAG_PATTERN = /mag|phot_.*_mean/i;
const SKIP_KEYS = new Set(["source_id", "SOURCE_ID", "DESIGNATION", "designation"]);

const severityVariant: Record<AnomalySeverity, "danger" | "warning" | "success"> = {
  high: "danger",
  medium: "warning",
  low: "success",
};

export default function SourceDetailPanel({ source, sourceId, anomalyInfo, onClose }: SourceDetailPanelProps) {
  const { t } = useTranslation("modules");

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

  if (!source || !sourceId) return null;

  return (
    <div className="w-80 shrink-0 overflow-y-auto rounded border border-graphite bg-slate p-4">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-text-primary">{t("cosmicQueries.sourceDetail.title")}</h3>
        <Button variant="ghost" size="sm" onClick={onClose}>X</Button>
      </div>

      <p className="mb-3 truncate font-data text-xs text-text-secondary">{sourceId}</p>

      {/* Anomaly badge */}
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

      {/* Coordinates */}
      {coords.length > 0 && (
        <Section title={t("cosmicQueries.sourceDetail.coordinates")}>
          {coords.map(([k, v]) => <DataRow key={k} label={k} value={v} />)}
        </Section>
      )}

      {/* Magnitudes */}
      {magnitudes.length > 0 && (
        <Section title={t("cosmicQueries.sourceDetail.magnitudes")}>
          {magnitudes.map(([k, v]) => <DataRow key={k} label={k} value={v} />)}
        </Section>
      )}

      {/* Other fields */}
      {other.length > 0 && (
        <Section title={t("cosmicQueries.sourceDetail.otherFields")}>
          {other.slice(0, 20).map(([k, v]) => <DataRow key={k} label={k} value={v} />)}
          {other.length > 20 && (
            <p className="text-xs text-text-tertiary">+{other.length - 20} {t("cosmicQueries.sourceDetail.moreFields")}</p>
          )}
        </Section>
      )}
    </div>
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
