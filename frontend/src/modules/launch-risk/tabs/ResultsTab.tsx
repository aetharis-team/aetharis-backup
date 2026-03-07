import { useTranslation } from "react-i18next";
import type { TFunction } from "i18next";
import RiskScoreDisplay from "../components/RiskScoreDisplay";
import RiskFactorsCard from "../components/RiskFactorsCard";
import HighRiskObjectsTable from "../components/HighRiskObjectsTable";
import DensityAnalysisCard from "../components/DensityAnalysisCard";
import type { RiskAssessmentResponse } from "../types";

interface ResultsTabProps {
  result: RiskAssessmentResponse | null;
}

const REC_MAP: Record<string, string> = {
  "Consider altitude adjustment to reduce debris exposure": "altitudeAdjustment",
  "Recommend detailed conjunction assessment with 18 SDS data": "conjunctionAssessment",
  "High debris population in target orbit - consider collision avoidance maneuver capability": "highDebris",
  "Launch conditions nominal - proceed with standard protocols": "nominal",
  "Elevated awareness recommended - monitor conjunction warnings": "elevatedAwareness",
  "Consider launch window optimization to reduce risk": "windowOptimization",
  "High risk conditions - recommend launch delay for detailed analysis": "highRisk",
};

const MONITOR_PATTERN = /^Monitor (\d+) tracked objects with close approach potential$/;

function translateRec(rec: string, t: TFunction): string {
  const monitorMatch = rec.match(MONITOR_PATTERN);
  if (monitorMatch) {
    return t("launchRisk.recommendations.monitorObjects", { count: Number(monitorMatch[1]) });
  }
  const key = REC_MAP[rec];
  if (key) {
    return t(`launchRisk.recommendations.${key}`);
  }
  return rec;
}

export default function ResultsTab({ result }: ResultsTabProps) {
  const { t } = useTranslation("modules");
  if (!result) {
    return (
      <div className="rounded-lg border border-graphite bg-obsidian p-8 text-center text-sm text-text-tertiary">
        {t("launchRisk.results.empty")}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {result.data_warnings && result.data_warnings.length > 0 && (
        <div className="rounded-lg border border-caution/30 bg-caution/10 p-4">
          <ul className="space-y-1">
            {result.data_warnings.map((w, i) => (
              <li key={`${i}-${w}`} className="text-sm text-caution">[WARN] {w}</li>
            ))}
          </ul>
        </div>
      )}

      <RiskScoreDisplay
        overallScore={result.overall_score}
        riskLevel={result.risk_level}
        successProbability={result.success_probability}
        collisionProbability={result.collision_probability}
      />

      <RiskFactorsCard factors={result.risk_factors} />

      <div>
        <h3 className="mb-3 text-sm font-medium text-text-secondary">{t("launchRisk.results.highRiskObjects")}</h3>
        <HighRiskObjectsTable objects={result.high_risk_objects} />
      </div>

      <DensityAnalysisCard density={result.density_analysis} />

      {result.recommendations.length > 0 && (
        <div className="rounded-lg border border-graphite bg-obsidian p-4">
          <h3 className="mb-3 text-sm font-medium text-text-secondary">{t("launchRisk.results.recommendations")}</h3>
          <ul className="space-y-2">
            {result.recommendations.map((rec) => (
              <li key={rec} className="flex gap-2 text-sm text-text-primary">
                <span className="text-text-tertiary">-</span>
                {translateRec(rec, t)}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
