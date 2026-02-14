import { useState, useCallback } from "react";
import { Button, LoadingSpinner } from "@/shared/components";
import AnomalyCard from "../components/AnomalyCard";
import { useDetectAnomalies, useInterpretAnomaly, useLLMStatus } from "../api";
import type { AnomalyResponse } from "../types";

interface AnomaliesTabProps {
  data: Record<string, unknown>[];
}

export default function AnomaliesTab({ data }: AnomaliesTabProps) {
  const [result, setResult] = useState<AnomalyResponse | null>(null);
  const [interpretations, setInterpretations] = useState<Record<number, string>>({});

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
        },
      },
    );
  }, [data, detectMutation]);

  const handleInterpret = useCallback(
    (index: number, anomaly: Record<string, unknown>) => {
      interpretMutation.mutate(anomaly, {
        onSuccess: (response) => {
          if (response.interpretation) {
            setInterpretations((prev) => ({ ...prev, [index]: response.interpretation! }));
          }
        },
      });
    },
    [interpretMutation],
  );

  if (data.length === 0) {
    return (
      <p className="text-sm text-text-tertiary">
        Run a search and get results first to detect anomalies.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      {/* Controls */}
      <div className="flex items-center gap-4">
        <Button onClick={handleDetect} isLoading={detectMutation.isPending}>
          Detect Anomalies
        </Button>
        {detectMutation.isPending && <LoadingSpinner size="sm" />}
      </div>

      {/* Stats summary */}
      {result && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <div className="rounded border border-graphite bg-slate p-3">
            <p className="text-xs text-text-tertiary">Total sources</p>
            <p className="font-data text-lg text-text-primary">{result.total_sources}</p>
          </div>
          <div className="rounded border border-graphite bg-slate p-3">
            <p className="text-xs text-text-tertiary">With anomalies</p>
            <p className="font-data text-lg text-text-primary">{result.sources_with_anomalies}</p>
          </div>
          <div className="rounded border border-graphite bg-slate p-3">
            <p className="text-xs text-text-tertiary">Total anomalies</p>
            <p className="font-data text-lg text-text-primary">{result.total_anomalies}</p>
          </div>
          <div className="rounded border border-graphite bg-slate p-3">
            <p className="text-xs text-text-tertiary">Anomaly rate</p>
            <p className="font-data text-lg text-text-primary">
              {(result.anomaly_rate * 100).toFixed(1)}%
            </p>
          </div>
        </div>
      )}

      {/* Anomaly cards */}
      {result && result.top_anomalies.length > 0 && (
        <div className="space-y-3">
          <p className="text-sm font-medium text-text-secondary">Top anomalies</p>
          {result.top_anomalies.map((anomaly, i) => (
            <AnomalyCard
              key={i}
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
        <p className="text-sm text-text-tertiary">No anomalies detected.</p>
      )}
    </div>
  );
}
