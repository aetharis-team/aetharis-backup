import { useTranslation } from "react-i18next";
import { Badge, Card } from "@/shared/components";
import type { OptimalWindow } from "../types";

interface WindowsTabProps {
  windows: OptimalWindow[];
}

const recVariant: Record<string, "success" | "info" | "warning" | "danger"> = {
  optimal: "success",
  preferred: "info",
  acceptable: "warning",
  elevated: "danger",
};

const levelVariant: Record<string, "success" | "warning" | "info" | "danger"> = {
  Low: "success",
  Medium: "warning",
  High: "info",
  Critical: "danger",
};

function formatHour(hour: number): string {
  return `${String(hour).padStart(2, "0")}:00 UTC`;
}

function translateDayLabel(dayLabel: string, t: (key: string, opts?: Record<string, unknown>) => string): string {
  if (dayLabel === "Today") return t("launchRisk.windows.today");
  if (dayLabel === "Tomorrow") return t("launchRisk.windows.tomorrow");
  const match = dayLabel.match(/^Day (\d+)$/);
  if (match) return t("launchRisk.windows.dayN", { n: match[1] });
  return dayLabel;
}

export default function WindowsTab({ windows }: WindowsTabProps) {
  const { t } = useTranslation("modules");

  if (windows.length === 0) {
    return (
      <div className="rounded-lg border border-graphite bg-obsidian p-8 text-center text-sm text-text-tertiary">
        {t("launchRisk.windows.empty")}
      </div>
    );
  }

  // Group by day_label
  const groups = new Map<string, OptimalWindow[]>();
  for (const w of windows) {
    const existing = groups.get(w.day_label) ?? [];
    existing.push(w);
    groups.set(w.day_label, existing);
  }

  return (
    <div className="space-y-6">
      {Array.from(groups.entries()).map(([dayLabel, dayWindows]) => (
        <div key={dayLabel} className="space-y-3">
          <h3 className="text-sm font-medium text-text-secondary">{translateDayLabel(dayLabel, t)}</h3>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {dayWindows.map((w) => (
              <Card key={w.window_datetime} spectralColor={w.is_best ? "#3fb950" : undefined}>
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-data text-lg text-text-primary">
                      {formatHour(w.window_hour_utc)}
                    </span>
                    {w.is_best && (
                      <span className="rounded bg-emission/15 px-2 py-0.5 text-xs font-medium text-emission">
                        {t("launchRisk.windows.best")}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-data text-sm text-text-secondary">
                      {t("launchRisk.windows.score")}: {w.risk_score.toFixed(1)}
                    </span>
                    <Badge variant={levelVariant[w.risk_level] ?? "info"} size="sm">
                      {t(`launchRisk.levels.${w.risk_level}`)}
                    </Badge>
                  </div>
                  <Badge variant={recVariant[w.recommendation] ?? "info"} size="sm">
                    {t(`launchRisk.windows.rec_${w.recommendation}`)}
                  </Badge>
                </div>
              </Card>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
