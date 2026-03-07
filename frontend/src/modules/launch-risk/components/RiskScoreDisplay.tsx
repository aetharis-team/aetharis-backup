import { useTranslation } from "react-i18next";
import { Badge } from "@/shared/components";

interface RiskScoreDisplayProps {
  overallScore: number;
  riskLevel: string;
  successProbability: number;
  collisionProbability: number;
}

const levelVariant: Record<string, "success" | "warning" | "info" | "danger"> = {
  Low: "success",
  Medium: "warning",
  High: "info",
  Critical: "danger",
};

const levelColor: Record<string, string> = {
  Low: "text-emission",
  Medium: "text-caution",
  High: "text-stellar",
  Critical: "text-flare",
};

export default function RiskScoreDisplay({
  overallScore,
  riskLevel,
  successProbability,
  collisionProbability,
}: RiskScoreDisplayProps) {
  const { t } = useTranslation("modules");
  const colorClass = levelColor[riskLevel] ?? "text-text-primary";

  return (
    <div className="flex flex-col items-center gap-4 rounded-lg border border-graphite bg-obsidian p-6">
      <div className="flex flex-col items-center gap-2">
        <span className={`font-data text-5xl font-bold ${colorClass}`}>
          {overallScore.toFixed(1)}
        </span>
        <span className="text-xs text-text-tertiary">/ 100</span>
      </div>
      <Badge variant={levelVariant[riskLevel] ?? "info"}>{t(`launchRisk.levels.${riskLevel}`)}</Badge>
      <div className="flex gap-6 text-center">
        <div>
          <p className="font-data text-lg text-text-primary">
            {successProbability.toFixed(1)}%
          </p>
          <p className="text-xs text-text-secondary">{t("launchRisk.results.successProbability")}</p>
        </div>
        <div>
          <p className="font-data text-lg text-text-primary">
            {collisionProbability < 0.001
              ? "< 0.001%"
              : `${collisionProbability.toFixed(collisionProbability < 1 ? 3 : 1)}%`}
          </p>
          <p className="text-xs text-text-secondary">{t("launchRisk.results.collisionProbability")}</p>
        </div>
      </div>
    </div>
  );
}
