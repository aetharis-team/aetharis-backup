import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { useAssessmentHistory, useDeleteAssessment } from "../hooks";
import type { AssessmentHistoryItem } from "@/api/types";

interface HistoryTabProps {
  onLoad: (id: string) => void;
}

const LEVEL_COLORS: Record<string, string> = {
  Low: "text-green-400",
  Medium: "text-caution",
  High: "text-orange-400",
  Critical: "text-alert",
};

function HistoryRow({ item, onLoad, onDelete }: {
  item: AssessmentHistoryItem;
  onLoad: (id: string) => void;
  onDelete: (id: string) => void;
}) {
  const { t } = useTranslation("modules");
  const date = new Date(item.created_at);
  const formatted = `${date.toLocaleDateString()} ${date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;

  return (
    <div className="flex items-center justify-between rounded-md border border-graphite bg-obsidian p-3">
      <div className="flex-1">
        <div className="flex items-center gap-3">
          <span className="text-sm font-medium text-text-primary">{item.launch_site}</span>
          <span className="text-xs text-text-tertiary">{item.target_orbit}</span>
          <span className={`text-xs font-medium ${LEVEL_COLORS[item.risk_level] ?? "text-text-tertiary"}`}>
            {t(`launchRisk.levels.${item.risk_level}`)}
          </span>
        </div>
        <div className="mt-1 flex items-center gap-3 text-xs text-text-tertiary">
          <span>{t("launchRisk.history.score")}: {item.overall_score.toFixed(1)}</span>
          <span>{formatted}</span>
        </div>
      </div>
      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => onLoad(item.id)}
          className="rounded px-2 py-1 text-xs text-stellar hover:bg-stellar/10"
        >
          {t("launchRisk.history.load")}
        </button>
        <button
          type="button"
          onClick={() => onDelete(item.id)}
          className="rounded px-2 py-1 text-xs text-alert hover:bg-alert/10"
        >
          {t("launchRisk.history.delete")}
        </button>
      </div>
    </div>
  );
}

export default function HistoryTab({ onLoad }: HistoryTabProps) {
  const { t } = useTranslation("modules");
  const { data, isLoading, isError } = useAssessmentHistory();
  const deleteMutation = useDeleteAssessment();

  useEffect(() => {
    if (isError) {
      toast.error(t("launchRisk.history.loadError"));
    }
  }, [isError, t]);

  if (isLoading) {
    return <div className="text-sm text-text-tertiary">{t("launchRisk.history.loading")}</div>;
  }

  if (isError) {
    return (
      <div className="rounded-lg border border-alert/30 bg-alert/5 p-4 text-sm text-alert">
        {t("launchRisk.history.loadError")}
      </div>
    );
  }

  if (!data || data.items.length === 0) {
    return (
      <div className="rounded-lg border border-graphite bg-obsidian p-8 text-center text-sm text-text-tertiary">
        {t("launchRisk.history.empty")}
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium text-text-secondary">
          {t("launchRisk.history.title")} ({data.total})
        </h3>
      </div>
      {data.items.map((item) => (
        <HistoryRow
          key={item.id}
          item={item}
          onLoad={onLoad}
          onDelete={(id) => deleteMutation.mutate(id, { onError: () => toast.error(t("launchRisk.history.deleteError")) })}
        />
      ))}
    </div>
  );
}
