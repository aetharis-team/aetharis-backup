import { useTranslation } from "react-i18next";
import { Card, Badge } from "@/shared/components";
import type { DensityAnalysisSchema } from "@/api/types";

interface DensityAnalysisCardProps {
  density: DensityAnalysisSchema;
}

const levelVariant: Record<string, "success" | "warning" | "info" | "danger"> = {
  low: "success",
  moderate: "warning",
  elevated: "info",
  high: "danger",
};

export default function DensityAnalysisCard({ density }: DensityAnalysisCardProps) {
  const { t } = useTranslation("modules");

  if (density.data_available === false) {
    return (
      <Card>
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-sm font-medium text-text-secondary">{t("launchRisk.density.title")}</h3>
          <Badge variant="warning" size="sm">N/A</Badge>
        </div>
        <p className="text-sm text-text-tertiary">{t("launchRisk.density.unavailable")}</p>
      </Card>
    );
  }

  const isUnknownLevel =
    !density.risk_level ||
    density.risk_level === "unknown";

  return (
    <Card>
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-sm font-medium text-text-secondary">{t("launchRisk.density.title")}</h3>
        {!isUnknownLevel && (
          <Badge variant={levelVariant[density.risk_level] ?? "info"} size="sm">
            {density.risk_level}
          </Badge>
        )}
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="rounded border border-graphite bg-slate p-2 text-center">
          <p className="font-data text-lg text-text-primary">{density.total_objects}</p>
          <p className="text-xs text-text-secondary">{t("launchRisk.density.totalObjects")}</p>
        </div>
        <div className="rounded border border-graphite bg-slate p-2 text-center">
          <p className="font-data text-lg text-text-primary">{density.debris_count}</p>
          <p className="text-xs text-text-secondary">{t("launchRisk.density.debris")}</p>
        </div>
        <div className="rounded border border-graphite bg-slate p-2 text-center">
          <p className="font-data text-lg text-text-primary">{density.satellite_count}</p>
          <p className="text-xs text-text-secondary">{t("launchRisk.density.satellites")}</p>
        </div>
        <div className="rounded border border-graphite bg-slate p-2 text-center">
          <p className="font-data text-lg text-text-primary">{density.rocket_body_count}</p>
          <p className="text-xs text-text-secondary">{t("launchRisk.density.rocketBodies")}</p>
        </div>
      </div>
      <div className="mt-3 space-y-1 text-xs text-text-tertiary">
        <p>{t("launchRisk.density.altitudeBand")} {density.altitude_band}</p>
        <p>{t("launchRisk.density.density")} {density.density_per_1000km3.toFixed(4)} {t("launchRisk.density.unit")}</p>
      </div>
    </Card>
  );
}
