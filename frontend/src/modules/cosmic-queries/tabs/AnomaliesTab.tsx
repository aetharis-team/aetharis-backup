import { useState, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Button, LoadingSpinner } from "@/shared/components";
import AnomalyCard from "../components/AnomalyCard";
import { useDetectAnomalies, useInterpretAnomaly, useLLMStatus } from "../hooks";
import type { AnomalyResponse } from "@/api/types";
import type { CatalogRow } from "../types";

interface AnomaliesTabProps {
  data: CatalogRow[];
  onAnomalyResult?: (result: AnomalyResponse) => void;
}

export default function AnomaliesTab({ data, onAnomalyResult }: AnomaliesTabProps) {
  const { t } = useTranslation("modules");
  const [result, setResult] = useState<AnomalyResponse | null>(null);
  const [sigmaThreshold, setSigmaThreshold] = useState(3.0);
  const [detectPhotometric, setDetectPhotometric] = useState(true);
  const [detectAstrometric, setDetectAstrometric] = useState(true);
  const [detectColor, setDetectColor] = useState(true);
  const [detectMissing, setDetectMissing] = useState(true);
  const [interpretations, setInterpretations] = useState<Record<number, string>>({});
  const [interpretError, setInterpretError] = useState<string | null>(null);
  const [interpretingIndex, setInterpretingIndex] = useState<number | null>(null);

  const detectMutation = useDetectAnomalies();
  const interpretMutation = useInterpretAnomaly();
  const llmStatus = useLLMStatus();

  const handleDetect = useCallback(() => {
    detectMutation.mutate(
      {
        data,
        sigma_threshold: sigmaThreshold,
        detect_photometric: detectPhotometric,
        detect_astrometric: detectAstrometric,
        detect_color: detectColor,
        detect_missing: detectMissing,
      },
      {
        onSuccess: (response) => {
          setResult(response);
          setInterpretations({});
          onAnomalyResult?.(response);
        },
        onError: () => toast.error(t("cosmicQueries.anomalies.detectError")),
      },
    );
  }, [data, detectMutation, sigmaThreshold, detectPhotometric, detectAstrometric, detectColor, detectMissing, t, onAnomalyResult]);

  const handleInterpret = useCallback(
    (index: number, anomaly: Record<string, unknown>) => {
      setInterpretError(null);
      setInterpretingIndex(index);
      interpretMutation.mutate(anomaly, {
        onSuccess: (response) => {
          setInterpretingIndex(null);
          if (response.success) {
            if (response.interpretation) {
              setInterpretations((prev) => ({ ...prev, [index]: response.interpretation! }));
            } else {
              setInterpretError(t("cosmicQueries.anomalies.emptyInterpretation"));
            }
          } else {
            setInterpretError(response.error ?? t("cosmicQueries.anomalies.interpretError"));
          }
        },
        onError: () => {
          setInterpretingIndex(null);
          setInterpretError(t("cosmicQueries.anomalies.interpretError"));
        },
      });
    },
    [interpretMutation, t],
  );

  if (data.length === 0) {
    return (
      <p className="text-sm text-text-tertiary">
        {t("cosmicQueries.anomalies.empty")}
      </p>
    );
  }

  return (
    <div className="space-y-4">
      {/* Settings */}
      <div className="space-y-3 rounded border border-graphite bg-slate p-4">
        <div>
          <label htmlFor="sigma-threshold" className="mb-1 block text-sm text-text-secondary">
            {t("cosmicQueries.anomalies.sigmaThreshold")} ({sigmaThreshold.toFixed(1)}σ)
          </label>
          <input
            id="sigma-threshold"
            type="range"
            min={2}
            max={5}
            step={0.1}
            value={sigmaThreshold}
            onChange={(e) => setSigmaThreshold(parseFloat(e.target.value))}
            className="w-48 accent-stellar"
          />
        </div>
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
          {([
            ["detectPhotometric", detectPhotometric, setDetectPhotometric, "photometric"],
            ["detectAstrometric", detectAstrometric, setDetectAstrometric, "astrometric"],
            ["detectColor", detectColor, setDetectColor, "color"],
            ["detectMissing", detectMissing, setDetectMissing, "missing"],
          ] as const).map(([key, val, setter, typeKey]) => (
            <label key={key} className="flex items-center gap-2 text-sm text-text-primary">
              <input
                type="checkbox"
                checked={val as boolean}
                onChange={(e) => (setter as (v: boolean) => void)(e.target.checked)}
                className="accent-stellar"
              />
              {t(`cosmicQueries.anomalies.types.${typeKey}`)}
            </label>
          ))}
        </div>
      </div>

      {/* Controls */}
      <div className="flex items-center gap-4">
        <Button onClick={handleDetect} isLoading={detectMutation.isPending}>
          {t("cosmicQueries.anomalies.detect")}
        </Button>
        {detectMutation.isPending && <LoadingSpinner size="sm" />}
        {llmStatus.data?.available && llmStatus.data.provider && (
          <span className="text-xs text-text-tertiary">
            {llmStatus.data.provider}
            {llmStatus.data.model && ` / ${llmStatus.data.model}`}
          </span>
        )}
      </div>

      {/* Stats summary */}
      {result && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <div className="rounded border border-graphite bg-slate p-3">
            <p className="text-xs text-text-tertiary">{t("cosmicQueries.anomalies.totalSources")}</p>
            <p className="font-data text-lg text-text-primary">{result.total_sources}</p>
          </div>
          <div className="rounded border border-graphite bg-slate p-3">
            <p className="text-xs text-text-tertiary">{t("cosmicQueries.anomalies.withAnomalies")}</p>
            <p className="font-data text-lg text-text-primary">{result.sources_with_anomalies}</p>
          </div>
          <div className="rounded border border-graphite bg-slate p-3">
            <p className="text-xs text-text-tertiary">{t("cosmicQueries.anomalies.totalAnomalies")}</p>
            <p className="font-data text-lg text-text-primary">{result.total_anomalies}</p>
          </div>
          <div className="rounded border border-graphite bg-slate p-3">
            <p className="text-xs text-text-tertiary">{t("cosmicQueries.anomalies.anomalyRate")}</p>
            <p className="font-data text-lg text-text-primary">
              {result.anomaly_rate.toFixed(1)}%
            </p>
          </div>
        </div>
      )}

      {interpretError && (
        <p className="text-sm text-flare" role="alert">{interpretError}</p>
      )}

      {/* Anomaly cards */}
      {result && result.top_anomalies.length > 0 && (
        <div className="space-y-3">
          <p className="text-sm font-medium text-text-secondary">{t("cosmicQueries.anomalies.topAnomalies")}</p>
          {result.top_anomalies.map((anomaly, i) => (
            <AnomalyCard
              key={String(anomaly.source_id ?? i)}
              anomaly={anomaly}
              interpretation={interpretations[i]}
              isInterpreting={interpretingIndex === i}
              llmAvailable={llmStatus.data?.available ?? false}
              onInterpret={() => handleInterpret(i, anomaly)}
            />
          ))}
        </div>
      )}

      {/* Empty anomalies state */}
      {result && result.top_anomalies.length === 0 && (
        <p className="text-sm text-text-tertiary">{t("cosmicQueries.anomalies.noAnomalies")}</p>
      )}
    </div>
  );
}
