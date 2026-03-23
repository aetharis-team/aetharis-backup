import { useTranslation } from "react-i18next";
import { CenteredSpinner } from "@/shared/components";
import { useStats } from "../hooks";
import type { StatsResponse } from "@/api/types";

const STATUS_COLORS: Record<string, string> = {
  new: "bg-signal",
  reviewed: "bg-emission",
  archived: "bg-frost",
  false_positive: "bg-flare",
};

export default function StatsTab() {
  const { t } = useTranslation("modules");
  const { data, isLoading, isError } = useStats();

  if (isLoading) {
    return <CenteredSpinner />;
  }

  if (isError) {
    return (
      <div className="rounded-lg border border-alert/30 bg-alert/5 p-4 text-sm text-alert" role="alert">
        {t("discoveryEngine.stats.error")}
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
      {/* Dedicated counters */}
      <div className="grid grid-cols-3 gap-4 md:grid-cols-5">
        <div className="rounded border border-graphite bg-slate p-4">
          <p className="text-xs text-text-secondary">{t("discoveryEngine.stats.totalPois")}</p>
          <p className="font-data text-lg text-text-primary">{stats.total}</p>
        </div>
        <div className="rounded border border-signal/30 bg-slate p-4">
          <p className="text-xs text-signal">{t("discoveryEngine.stats.newPois")}</p>
          <p className="font-data text-lg text-text-primary">{stats.by_status.new ?? 0}</p>
        </div>
        <div className="rounded border border-emission/30 bg-slate p-4">
          <p className="text-xs text-emission">{t("discoveryEngine.stats.reviewedPois")}</p>
          <p className="font-data text-lg text-text-primary">{stats.by_status.reviewed ?? 0}</p>
        </div>
        <div className="rounded border border-flare/30 bg-slate p-4">
          <p className="text-xs text-flare">{t("discoveryEngine.stats.highPriority")}</p>
          <p className="font-data text-lg text-text-primary">{stats.high_priority}</p>
        </div>
        <div className="rounded border border-graphite bg-slate p-4">
          <p className="text-xs text-text-secondary">{t("discoveryEngine.stats.avgScore")}</p>
          <p className="font-data text-lg text-text-primary">{stats.avg_score.toFixed(1)}</p>
        </div>
      </div>

      {/* Status breakdown + Rules */}
      <div className="grid grid-cols-2 gap-4">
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
        <div className="rounded border border-graphite bg-slate p-4">
          <p className="text-xs text-text-secondary">{t("discoveryEngine.stats.rules")}</p>
          <p className="font-data text-lg text-text-primary">{totalRules}</p>
          <p className="text-xs text-text-tertiary">{enabledRules} {t("discoveryEngine.stats.enabled")}</p>
        </div>
      </div>
    </div>
  );
}
