import { useTranslation } from "react-i18next";
import { Badge, Button, Card } from "@/shared/components";
import type { AnomalyType, AnomalySeverity } from "../types";

interface AnomalyCardProps {
  anomaly: Record<string, unknown>;
  interpretation?: string;
  isInterpreting?: boolean;
  llmAvailable?: boolean;
  onInterpret: () => void;
}

const typeVariant: Record<AnomalyType, "info" | "warning" | "success" | "danger"> = {
  photometric: "info",
  astrometric: "warning",
  color: "info",
  missing: "danger",
};

const severityVariant: Record<AnomalySeverity, "danger" | "warning" | "success"> = {
  high: "danger",
  medium: "warning",
  low: "success",
};

const severityColors: Record<AnomalySeverity, string> = {
  high: "#f85149",
  medium: "#d29922",
  low: "#3fb950",
};

export default function AnomalyCard({
  anomaly,
  interpretation,
  isInterpreting,
  llmAvailable = false,
  onInterpret,
}: AnomalyCardProps) {
  const { t } = useTranslation("modules");
  const score = typeof anomaly.score === "number" ? anomaly.score : 0;
  const type = (anomaly.type as AnomalyType) ?? "photometric";
  const severity = (anomaly.severity as AnomalySeverity) ?? "low";

  return (
    <Card spectralColor={severityColors[severity]}>
      <div className="flex items-start justify-between">
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <span className="font-data text-lg font-semibold text-text-primary">
              {score.toFixed(2)}
            </span>
            <Badge variant={typeVariant[type]} size="sm">
              {t(`cosmicQueries.anomalies.types.${type}`)}
            </Badge>
            <Badge variant={severityVariant[severity]} size="sm">
              {t(`cosmicQueries.anomalies.severities.${severity}`)}
            </Badge>
          </div>
          {anomaly.source_id != null && (
            <p className="text-xs text-text-tertiary">
              {t("cosmicQueries.anomalies.source")} {String(anomaly.source_id)}
            </p>
          )}
        </div>
        <Button
          variant="ghost"
          size="sm"
          onClick={onInterpret}
          isLoading={isInterpreting}
          disabled={!llmAvailable || isInterpreting}
          title={!llmAvailable ? t("cosmicQueries.anomalies.interpretUnavailable") : undefined}
        >
          {t("cosmicQueries.anomalies.interpret")}
        </Button>
      </div>
      {interpretation != null && interpretation !== "" && (
        <div className="mt-3 rounded bg-slate p-3 text-sm text-text-secondary">
          {String(interpretation)}
        </div>
      )}
    </Card>
  );
}
