import { useTranslation } from "react-i18next";
import { LoadingSpinner } from "@/shared/components";
import { useStats } from "../api";
import type { StatsResponse } from "../types";

const STATUS_COLORS: Record<string, string> = {
  new: "bg-signal",
  reviewed: "bg-emission",
  archived: "bg-frost",
  false_positive: "bg-flare",
};

export default function StatsTab() {
  const { t } = useTranslation("modules");
  const { data, isLoading } = useStats();

  if (isLoading) {
    return (
      <div className="flex justify-center py-8">
        <LoadingSpinner size="md" />
      </div>
    );
  }

  if (!data) {
    return <p className="py-8 text-center text-sm text-text-tertiary">{t("discoveryEngine.stats.empty")}</p>;
  }

  const stats = data as StatsResponse;
  const rules = stats.rules as Record<string, unknown>;
  const totalRules = (rules.total as number) ?? 0;
  const enabledRules = (rules.enabled as number) ?? 0;
  const maxStatus = Math.max(...Object.values(stats.by_status), 1);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {/* Total POIs */}
        <div className="rounded border border-graphite bg-slate p-4">
          <p className="text-xs text-text-secondary">{t("discoveryEngine.stats.totalPois")}</p>
          <p className="font-data text-lg text-text-primary">{stats.total}</p>
        </div>

        {/* By Status */}
        <div className="rounded border border-graphite bg-slate p-4">
          <p className="mb-2 text-xs text-text-secondary">{t("discoveryEngine.stats.byStatus")}</p>
          <div className="space-y-1">
            {Object.entries(stats.by_status).map(([status, count]) => (
              <div key={status} className="flex items-center gap-2">
                <div
                  className={`h-2 rounded ${STATUS_COLORS[status] ?? "bg-frost"}`}
                  style={{ width: `${(count / maxStatus) * 100}%`, minWidth: "4px" }}
                />
                <span className="text-xs text-text-tertiary">
                  {status}: {count}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Avg Score */}
        <div className="rounded border border-graphite bg-slate p-4">
          <p className="text-xs text-text-secondary">{t("discoveryEngine.stats.avgScore")}</p>
          <p className="font-data text-lg text-text-primary">{stats.avg_score.toFixed(1)}</p>
        </div>

        {/* Rules */}
        <div className="rounded border border-graphite bg-slate p-4">
          <p className="text-xs text-text-secondary">{t("discoveryEngine.stats.rules")}</p>
          <p className="font-data text-lg text-text-primary">{totalRules}</p>
          <p className="text-xs text-text-tertiary">{enabledRules} {t("discoveryEngine.stats.enabled")}</p>
        </div>
      </div>
    </div>
  );
}
