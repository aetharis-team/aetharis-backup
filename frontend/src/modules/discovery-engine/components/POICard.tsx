import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Button, Card } from "@/shared/components";
import type { POIResponse, POIStatus } from "@/api/types";
import StatusBadge from "./StatusBadge";

interface POICardProps {
  poi: POIResponse;
  onStatusChange: (poiId: string, status: POIStatus) => void;
  onInterpret: (poiId: string) => void;
  isInterpreting?: boolean;
  onOpenDetail?: (poiId: string) => void;
}

function scoreColor(score: number): string {
  if (score > 70) return "#f85149";
  if (score > 40) return "#d29922";
  return "#3fb950";
}

const STATUS_OPTIONS: POIStatus[] = ["new", "reviewed", "archived", "false_positive"];

export default function POICard({ poi, onStatusChange, onInterpret, isInterpreting, onOpenDetail }: POICardProps) {
  const { t } = useTranslation("modules");
  const handleStatusChange = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => {
      onStatusChange(poi.id, e.target.value as POIStatus);
    },
    [poi.id, onStatusChange],
  );

  const handleInterpret = useCallback(() => {
    onInterpret(poi.id);
  }, [poi.id, onInterpret]);

  const matchCount = poi.external_matches?.length ?? 0;

  return (
    <Card spectralColor={scoreColor(poi.score)}>
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex items-center gap-3">
            <span className="font-data text-lg text-text-primary">{poi.score.toFixed(1)}</span>
            <span className="text-sm text-text-secondary">{poi.rule_name}</span>
            <StatusBadge status={poi.status as POIStatus} />
            {matchCount > 0 && (
              <span className="text-xs text-text-tertiary">
                {t("discoveryEngine.pois.match", { count: matchCount })}
              </span>
            )}
          </div>
          <p className="font-data text-xs text-text-tertiary">
            {t("discoveryEngine.pois.ra")} {poi.ra.toFixed(4)} {t("discoveryEngine.pois.dec")} {poi.dec.toFixed(4)}
          </p>
          {poi.interpretation && (
            <div className="mt-2 rounded bg-slate p-3 text-sm text-text-secondary">
              {poi.interpretation}
            </div>
          )}
        </div>
        <div className="flex flex-shrink-0 items-center gap-2">
          <div>
            <label htmlFor={`status-${poi.id}`} className="sr-only">{t("discoveryEngine.pois.statusLabel")}</label>
            <select
              id={`status-${poi.id}`}
              value={poi.status}
              onChange={handleStatusChange}
              className="rounded border border-graphite bg-slate px-2 py-1 text-xs text-text-primary"
            >
              {STATUS_OPTIONS.map((s) => (
                <option key={s} value={s}>{t(`discoveryEngine.pois.statusLabels.${s}`)}</option>
              ))}
            </select>
          </div>
          {onOpenDetail && (
            <Button variant="ghost" size="sm" onClick={() => onOpenDetail(poi.id)}>
              {t("discoveryEngine.pois.details")}
            </Button>
          )}
          <Button variant="ghost" size="sm" onClick={handleInterpret} isLoading={isInterpreting}>
            {t("discoveryEngine.pois.interpret")}
          </Button>
        </div>
      </div>
    </Card>
  );
}
