import { useState } from "react";
import { useTranslation } from "react-i18next";
import { AnimatePresence, motion } from "motion/react";
import { Button, LoadingSpinner } from "@/shared/components";
import { useFormulaVersions } from "@/features/formulas/hooks";
import type { FormulaVersionResponse } from "@/api/types";

export interface FormulaVersionsPanelProps {
  formulaKey: string;
  currentVersion: number;
  onRevert: (targetVersion: number) => void;
}

export default function FormulaVersionsPanel({
  formulaKey,
  currentVersion,
  onRevert,
}: FormulaVersionsPanelProps) {
  const { t } = useTranslation("modules");
  const [showVersions, setShowVersions] = useState(false);
  const { data: versionsData, isLoading } = useFormulaVersions(
    formulaKey,
    showVersions,
  );

  return (
    <div>
      <button
        type="button"
        className="text-xs text-signal hover:underline"
        onClick={() => setShowVersions(!showVersions)}
      >
        {showVersions
          ? t("formulas.versions.hide", "Hide version history")
          : t("formulas.versions.show", "Show version history")}
      </button>

      <AnimatePresence>
        {showVersions && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.15 }}
            className="mt-2 overflow-hidden"
          >
            {isLoading ? (
              <div className="flex justify-center py-4">
                <LoadingSpinner size="sm" />
              </div>
            ) : (
              <div className="space-y-1">
                {versionsData?.versions.map((v: FormulaVersionResponse) => (
                  <div
                    key={v.id}
                    className="flex items-center justify-between rounded bg-void px-3 py-2"
                  >
                    <div className="flex items-center gap-3">
                      <span className="font-data text-xs font-semibold text-text-primary">
                        v{v.version}
                      </span>
                      <span className="text-xs text-frost">
                        {v.change_summary || "--"}
                      </span>
                      <span className="text-xs text-text-tertiary">
                        {new Date(v.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    {v.version !== currentVersion && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => onRevert(v.version)}
                      >
                        {t("formulas.versions.revert", "Revert")}
                      </Button>
                    )}
                  </div>
                ))}
                {(!versionsData?.versions ||
                  versionsData.versions.length === 0) && (
                  <p className="py-2 text-center text-xs text-frost">
                    {t("formulas.versions.empty", "No version history.")}
                  </p>
                )}
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
