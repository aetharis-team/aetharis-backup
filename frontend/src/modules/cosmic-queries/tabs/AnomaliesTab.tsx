import { useState, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Button, LoadingSpinner } from "@/shared/components";
import AnomalyCard from "../components/AnomalyCard";
import { useDetectAnomalies, useInterpretAnomaly, useLLMStatus } from "../api";
import type { AnomalyResponse } from "../types";

interface AnomaliesTabProps {
  data: Record<string, unknown>[];
  onAnomalyResult?: (result: AnomalyResponse) => void;
}

export default function AnomaliesTab({ data, onAnomalyResult }: AnomaliesTabProps) {
  const { t } = useTranslation("modules");
  const [result, setResult] = useState<AnomalyResponse | null>(null);
  const [interpretations, setInterpretations] = useState<Record<number, string>>({});
  const [interpretError, setInterpretError] = useState<string | null>(null);

  const detectMutation = useDetectAnomalies();
  const interpretMutation = useInterpretAnomaly();
  const llmStatus = useLLMStatus();

  const handleDetect = useCallback(() => {
    detectMutation.mutate(
      {
        data,
        sigma_threshold: 3.0,
        detect_photometric: true,
        detect_astrometric: true,
        detect_color: true,
        detect_missing: true,
      },
      {
        onSuccess: (response) => {
          setResult(response);
          setInterpretations({});
          onAnomalyResult?.(response);
        },
      },
    );
  }, [data, detectMutation]);

  const handleInterpret = useCallback(
    (index: number, anomaly: Record<string, unknown>) => {
      setInterpretError(null);
      interpretMutation.mutate(anomaly, {
        onSuccess: (response) => {
          if (response.success && response.interpretation) {
            setInterpretations((prev) => ({ ...prev, [index]: response.interpretation! }));
          } else if (!response.success) {
            setInterpretError(response.error ?? t("cosmicQueries.anomalies.interpretError"));
          }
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
      {/* Controls */}
      <div className="flex items-center gap-4">
        <Button onClick={handleDetect} isLoading={detectMutation.isPending}>
          {t("cosmicQueries.anomalies.detect")}
        </Button>
        {detectMutation.isPending && <LoadingSpinner size="sm" />}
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
              isInterpreting={interpretMutation.isPending}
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
