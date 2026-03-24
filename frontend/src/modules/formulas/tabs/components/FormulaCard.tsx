import { useTranslation } from "react-i18next";
import { AnimatePresence, motion } from "motion/react";
import {
  Card,
  Badge,
  Button,
  FormulaDisplay,
} from "@/shared/components";
import type {
  FormulaResponse,
  FormulaUpdateRequest,
} from "@/api/types";
import FormulaEditForm from "./FormulaEditForm";
import FormulaVersionsPanel from "./FormulaVersionsPanel";

export interface FormulaCardProps {
  formula: FormulaResponse;
  isExpanded: boolean;
  isEditing: boolean;
  onToggleExpand: () => void;
  onToggleEdit: () => void;
  onSave: (req: FormulaUpdateRequest) => void;
  onRevert: (targetVersion: number) => void;
  isSaving: boolean;
}

export default function FormulaCard({
  formula,
  isExpanded,
  isEditing,
  onToggleExpand,
  onToggleEdit,
  onSave,
  onRevert,
  isSaving,
}: FormulaCardProps) {
  const { t } = useTranslation("modules");

  return (
    <Card>
      {/* Header row */}
      <button
        type="button"
        className="flex w-full items-center justify-between text-left"
        onClick={onToggleExpand}
      >
        <div className="flex items-center gap-3">
          <span className="font-data text-sm text-text-primary">
            {formula.name ?? formula.key}
          </span>
          {formula.category && (
            <Badge variant="info" size="sm">
              {formula.category}
            </Badge>
          )}
          <span className="font-data text-xs text-frost">v{formula.version}</span>
        </div>
        <span className="text-xs text-frost">
          {isExpanded ? "[-]" : "[+]"}
        </span>
      </button>

      {/* LaTeX preview (always visible) */}
      {formula.latex && (
        <div className="mt-2">
          <FormulaDisplay latex={formula.latex} />
        </div>
      )}

      {/* Expanded content */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.15 }}
            className="overflow-hidden"
          >
            <div className="mt-3 space-y-3 border-t border-graphite pt-3">
              {/* Expression */}
              <div>
                <span className="text-xs text-frost">
                  {t("formulas.manage.expression", "Expression")}
                </span>
                <p className="mt-1 rounded bg-void px-3 py-2 font-data text-xs text-text-primary">
                  {formula.expression}
                </p>
              </div>

              {/* Parameters */}
              {formula.parameters &&
                Object.keys(formula.parameters).length > 0 && (
                  <div>
                    <span className="text-xs text-frost">
                      {t("formulas.manage.parameters", "Parameters")}
                    </span>
                    <div className="mt-1 flex flex-wrap gap-2">
                      {Object.entries(formula.parameters).map(
                        ([name, spec]) => (
                          <span
                            key={name}
                            className="rounded bg-slate px-2 py-1 font-data text-xs text-text-secondary"
                          >
                            {name}={String((spec as { default?: number }).default ?? "?")}
                          </span>
                        ),
                      )}
                    </div>
                  </div>
                )}

              {/* Actions */}
              <div className="flex gap-2">
                <Button variant="secondary" size="sm" onClick={onToggleEdit}>
                  {isEditing
                    ? t("formulas.manage.cancelEdit", "Cancel")
                    : t("formulas.manage.edit", "Edit")}
                </Button>
              </div>

              {/* Edit form */}
              <AnimatePresence>
                {isEditing && (
                  <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.15 }}
                  >
                    <FormulaEditForm
                      formula={formula}
                      onSave={onSave}
                      onCancel={onToggleEdit}
                      isSaving={isSaving}
                    />
                  </motion.div>
                )}
              </AnimatePresence>

              {/* Version history */}
              <FormulaVersionsPanel
                formulaKey={formula.key}
                currentVersion={formula.version}
                onRevert={onRevert}
              />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </Card>
  );
}
