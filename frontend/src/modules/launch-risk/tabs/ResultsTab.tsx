import { useTranslation } from "react-i18next";
import RiskScoreDisplay from "../components/RiskScoreDisplay";
import RiskFactorsCard from "../components/RiskFactorsCard";
import HighRiskObjectsTable from "../components/HighRiskObjectsTable";
import DensityAnalysisCard from "../components/DensityAnalysisCard";
import type { RiskAssessmentResponse } from "../types";

interface ResultsTabProps {
  result: RiskAssessmentResponse | null;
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
            {result.recommendations.map((rec, i) => (
              <li key={i} className="flex gap-2 text-sm text-text-primary">
                <span className="text-text-tertiary">-</span>
                {rec}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
