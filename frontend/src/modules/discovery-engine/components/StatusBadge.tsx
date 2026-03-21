import { useTranslation } from "react-i18next";
import type { POIStatus } from "@/api/types";

interface StatusBadgeProps {
  status: POIStatus;
}

const statusClasses: Record<POIStatus, string> = {
  new: "bg-signal/15 text-signal",
  reviewed: "bg-emission/15 text-emission",
  archived: "bg-frost/15 text-frost",
  false_positive: "bg-flare/15 text-flare",
};

export default function StatusBadge({ status }: StatusBadgeProps) {
  const { t } = useTranslation("modules");
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${statusClasses[status]}`}
    >
      {t(`discoveryEngine.pois.statusLabels.${status}`)}
    </span>
  );
}
