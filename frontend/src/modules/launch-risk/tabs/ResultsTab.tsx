import { useTranslation } from "react-i18next";
import RiskScoreDisplay from "../components/RiskScoreDisplay";
import RiskFactorsCard from "../components/RiskFactorsCard";
import HighRiskObjectsTable from "../components/HighRiskObjectsTable";
import DensityAnalysisCard from "../components/DensityAnalysisCard";
import type { RiskAssessmentResponse, Recommendation } from "@/api/types";
import type { DensityAnalysis } from "../types";

interface ResultsTabProps {
  result: RiskAssessmentResponse | null;
}

const URGENCY_STYLES: Record<string, string> = {
  nominal: "bg-green-500/10 text-green-400 border-green-500/20",
  caution: "bg-caution/10 text-caution border-caution/20",
  warning: "bg-orange-500/10 text-orange-400 border-orange-500/20",
  critical: "bg-alert/10 text-alert border-alert/20",
};

const URGENCY_BADGE: Record<string, string> = {
  nominal: "bg-green-500/20 text-green-400",
  caution: "bg-caution/20 text-caution",
  warning: "bg-orange-500/20 text-orange-400",
  critical: "bg-alert/20 text-alert",
};

function RecommendationCard({ rec }: { rec: Recommendation }) {
  const { t } = useTranslation("modules");
  const style = URGENCY_STYLES[rec.urgency] ?? URGENCY_STYLES.nominal;
  const badge = URGENCY_BADGE[rec.urgency] ?? URGENCY_BADGE.nominal;

  const label = rec.key === "monitorObjects"
    ? t(`launchRisk.recommendations.${rec.key}`, { count: rec.count ?? 0 })
    : t(`launchRisk.recommendations.${rec.key}`, { defaultValue: rec.text });

  return (
    <div className={`rounded-md border p-3 ${style}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-1">
            <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${badge}`}>
              {t(`launchRisk.urgency.${rec.urgency}`)}
            </span>
            <span className="text-xs text-text-tertiary">
              {t(`launchRisk.recType.${rec.type}`)}
            </span>
          </div>
          <p className="text-sm">{label}</p>
        </div>
        {(rec.delta_v_ms != null || rec.timing) && (
          <div className="flex flex-col items-end gap-1 text-xs text-text-tertiary shrink-0">
            {rec.delta_v_ms != null && <span>{rec.delta_v_ms} m/s</span>}
            {rec.timing && <span>{rec.timing}</span>}
          </div>
        )}
      </div>
    </div>
  );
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

      <DensityAnalysisCard density={result.density_analysis as unknown as DensityAnalysis} />

      {result.recommendations.length > 0 && (
        <div>
          <h3 className="mb-3 text-sm font-medium text-text-secondary">{t("launchRisk.results.recommendations")}</h3>
          <div className="space-y-2">
            {result.recommendations.map((rec) => (
              <RecommendationCard key={rec.key} rec={rec} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
