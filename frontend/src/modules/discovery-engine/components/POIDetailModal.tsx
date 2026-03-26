import { useState, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Button, CenteredSpinner, Modal } from "@/shared/components";
import { usePOI, useUpdatePOIStatus } from "../hooks";
import { toast } from "sonner";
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
  const [localNotes, setLocalNotes] = useState("");
  const updateStatus = useUpdatePOIStatus();

  const poiNotes = poi?.notes;
  useEffect(() => {
    if (poiNotes !== undefined) setLocalNotes(poiNotes ?? "");
  }, [poi?.id, poiNotes]);

  const handleSaveNotes = () => {
    if (!poi) return;
    updateStatus.mutate(
      { poiId: poi.id, body: { status: poi.status as POIStatus, notes: localNotes.trim() || null } },
      {
        onSuccess: () => toast.success(t("discoveryEngine.poiDetail.notesSaved")),
        onError: () => toast.error(t("discoveryEngine.poiDetail.notesSaveFailed")),
      }
    );
  };

  return (
    <Modal open={poiId !== null} onClose={onClose}>
      {isLoading && <CenteredSpinner />}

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
              <div className="mb-2 rounded bg-slate p-3 text-sm text-text-secondary">
                {poi.interpretation}
              </div>
            ) : (
              <p className="mb-2 text-sm text-text-tertiary">{t("discoveryEngine.poiDetail.noInterpretation")}</p>
            )}
            <Button variant="ghost" size="sm" onClick={() => onInterpret(poi.id)} isLoading={isInterpreting}>
              {poi.interpretation ? t("discoveryEngine.poiDetail.reinterpret") : t("discoveryEngine.pois.interpret")}
            </Button>
          </div>

          {/* External matches */}
          {(poi.external_matches?.length ?? 0) > 0 && (
            <div>
              <h4 className="mb-2 text-xs font-medium uppercase tracking-wider text-text-secondary">
                {t("discoveryEngine.poiDetail.externalMatches")}
              </h4>
              <div className="space-y-1">
                {poi.external_matches?.map((m) => (
                  <div key={m.external_id} className="rounded bg-slate px-3 py-1.5">
                    <div className="flex items-center justify-between">
                      <div>
                        <span className="text-sm text-text-primary">{m.name}</span>
                        <span className="ml-2 text-xs text-text-tertiary">{m.source}</span>
                      </div>
                      <span className="font-data text-xs text-text-secondary">
                        {m.separation_arcsec.toFixed(2)}&quot; | {(m.confidence * 100).toFixed(0)}%
                      </span>
                    </div>
                    {(m.magnitude != null || m.variability_type || m.period_days != null) && (
                      <div className="mt-1 flex flex-wrap gap-2">
                        {m.magnitude != null && (
                          <span className="font-data text-xs text-text-secondary">
                            {m.magnitude_band ?? "mag"}={m.magnitude.toFixed(2)}
                          </span>
                        )}
                        {m.magnitude_max != null && m.magnitude_min != null && (
                          <span className="font-data text-xs text-text-secondary">
                            {m.magnitude_max.toFixed(2)}–{m.magnitude_min.toFixed(2)}
                          </span>
                        )}
                        {m.period_days != null && (
                          <span className="font-data text-xs text-text-secondary">
                            P={m.period_days.toFixed(4)}d
                          </span>
                        )}
                        {m.variability_type && (
                          <span className="rounded bg-graphite px-1.5 py-0.5 text-xs text-text-secondary">
                            {m.variability_type}
                          </span>
                        )}
                      </div>
                    )}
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
          <div>
            <h4 className="mb-1 text-xs font-medium uppercase tracking-wider text-text-secondary">
              {t("discoveryEngine.poiDetail.notes")}
            </h4>
            <textarea
              value={localNotes}
              onChange={(e) => setLocalNotes(e.target.value)}
              placeholder={t("discoveryEngine.poiDetail.notesPlaceholder")}
              rows={3}
              className="w-full rounded border border-graphite bg-void px-3 py-2 text-sm text-text-primary outline-none focus:border-stellar"
            />
            <div className="mt-2 flex justify-end">
              <Button
                variant="secondary"
                size="sm"
                onClick={handleSaveNotes}
                isLoading={updateStatus.isPending}
                disabled={localNotes === (poi.notes ?? "")}
              >
                {t("discoveryEngine.poiDetail.saveNotes")}
              </Button>
            </div>
          </div>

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
