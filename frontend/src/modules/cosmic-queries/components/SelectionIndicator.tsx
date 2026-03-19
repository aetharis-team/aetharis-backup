import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import { useIsSelectionActive, useSelectedCount, useCosmicSelectionStore } from "../store/selectionStore";

interface SelectionIndicatorProps {
  totalCount: number;
}

export default function SelectionIndicator({ totalCount }: SelectionIndicatorProps) {
  const { t } = useTranslation("modules");
  const isActive = useIsSelectionActive();
  const count = useSelectedCount();
  const clearSelection = useCosmicSelectionStore((s) => s.clearSelection);

  if (!isActive) return null;

  return (
    <div className="flex items-center gap-3 rounded border border-[#ffd700]/30 bg-[#ffd700]/10 px-3 py-1.5 text-sm">
      <span className="text-text-primary">
        {t("cosmicQueries.selection.count", { count, total: totalCount })}
      </span>
      <Button variant="ghost" size="sm" onClick={clearSelection}>
        {t("cosmicQueries.selection.clear")}
      </Button>
    </div>
  );
}
