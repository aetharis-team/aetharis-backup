import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button, LoadingSpinner, Modal } from "@/shared/components";
import { usePOI } from "../hooks";
import type { POIStatus } from "@/api/types";
import StatusBadge from "./StatusBadge";

interface POIDetailModalProps {
  poiId: string | null;
  onClose: () => void;
  onInterpret: (poiId: string) => void;
  onDelete?: (poiId: string) => void;
  isInterpreting?: boolean;
  isDeleting?: boolean;
}

export default function POIDetailModal({ poiId, onClose, onInterpret, onDelete, isInterpreting, isDeleting }: POIDetailModalProps) {
  const { t } = useTranslation("modules");
  const [showRawJSON, setShowRawJSON] = useState(false);
  const { data: poi, isLoading, isError } = usePOI(poiId);

  return (
    <Modal open={poiId !== null} onClose={onClose}>
      {isLoading && (
        <div className="flex justify-center py-8">
          <LoadingSpinner size="md" />
        </div>
      )}

      {isError && (
        <p className="py-8 text-center text-sm text-flare" role="alert">
          {t("discoveryEngine.poiDetail.fetchError")}
        </p>
      )}

      {poi && (
        <div className="max-h-[70vh] space-y-4 overflow-y-auto">
          {/* Header */}
          <div className="flex items-center gap-3">
            <span className="font-data text-2xl text-text-primary">{poi.score.toFixed(1)}</span>
            <span className="text-sm text-text-secondary">{poi.rule_name}</span>
            <StatusBadge status={poi.status as POIStatus} />
          </div>

          {/* Coordinates */}
          <p className="font-data text-xs text-text-tertiary">
            {t("discoveryEngine.pois.ra")} {poi.ra.toFixed(6)} | {t("discoveryEngine.pois.dec")} {poi.dec.toFixed(6)}
            {poi.region && <> | {poi.region}</>}
          </p>

          {/* Anomalies */}
          {poi.anomalies.length > 0 && (
            <div>
              <h4 className="mb-2 text-xs font-medium uppercase tracking-wider text-text-secondary">
                {t("discoveryEngine.poiDetail.anomalies")}
              </h4>
              <div className="space-y-1">
                {poi.anomalies.map((anom, idx) => (
                  <div key={`${String(anom.type ?? anom.anomaly_type)}-${idx}`} className="flex items-center justify-between rounded bg-slate px-3 py-1.5">
                    <span className="text-sm text-text-primary">{String(anom.type ?? anom.anomaly_type ?? "unknown")}</span>
                    {anom.score != null && (
                      <span className="font-data text-xs text-text-secondary">{Number(anom.score).toFixed(1)}</span>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Interpretation */}
          <div>
            <h4 className="mb-2 text-xs font-medium uppercase tracking-wider text-text-secondary">
              {t("discoveryEngine.poiDetail.interpretation")}
            </h4>
            {poi.interpretation ? (
              <div className="rounded bg-slate p-3 text-sm text-text-secondary">
                {poi.interpretation}
              </div>
            ) : (
              <div className="flex items-center gap-3">
                <span className="text-sm text-text-tertiary">{t("discoveryEngine.poiDetail.noInterpretation")}</span>
                <Button variant="ghost" size="sm" onClick={() => onInterpret(poi.id)} isLoading={isInterpreting}>
                  {t("discoveryEngine.pois.interpret")}
                </Button>
              </div>
            )}
          </div>

          {/* External matches */}
          {(poi.external_matches?.length ?? 0) > 0 && (
            <div>
              <h4 className="mb-2 text-xs font-medium uppercase tracking-wider text-text-secondary">
                {t("discoveryEngine.poiDetail.externalMatches")}
              </h4>
              <div className="space-y-1">
                {poi.external_matches?.map((m) => (
                  <div key={m.external_id} className="flex items-center justify-between rounded bg-slate px-3 py-1.5">
                    <div>
                      <span className="text-sm text-text-primary">{m.name}</span>
                      <span className="ml-2 text-xs text-text-tertiary">{m.source}</span>
                    </div>
                    <span className="font-data text-xs text-text-secondary">
                      {m.separation_arcsec.toFixed(2)}&quot; | {(m.confidence * 100).toFixed(0)}%
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Raw JSON */}
          <div>
            <button
              onClick={() => setShowRawJSON((v) => !v)}
              className="text-xs text-signal hover:text-signal/80"
            >
              {showRawJSON ? t("discoveryEngine.poiDetail.hideJSON") : t("discoveryEngine.poiDetail.showJSON")}
            </button>
            {showRawJSON && (
              <pre className="mt-2 max-h-48 overflow-auto rounded bg-slate p-3 font-data text-xs text-text-secondary">
                {JSON.stringify(poi.source_data, null, 2)}
              </pre>
            )}
          </div>

          {/* Notes */}
          {poi.notes && (
            <div>
              <h4 className="mb-1 text-xs font-medium uppercase tracking-wider text-text-secondary">
                {t("discoveryEngine.poiDetail.notes")}
              </h4>
              <p className="text-sm text-text-secondary">{poi.notes}</p>
            </div>
          )}

          {/* Delete */}
          {onDelete && (
            <div className="border-t border-graphite pt-4">
              <Button
                variant="danger"
                size="sm"
                onClick={() => onDelete(poi.id)}
                isLoading={isDeleting}
              >
                {t("discoveryEngine.poiDetail.delete")}
              </Button>
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}
