import { useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { CenteredSpinner } from "@/shared/components";
import {
  useAllFormulas,
  useUpdateFormula,
  useRevertFormula,
} from "@/features/formulas/hooks";
import { groupByModule } from "@/features/formulas/utils";
import ModuleSectionHeading from "@/features/formulas/components/ModuleSectionHeading";
import FormulaCard from "./components/FormulaCard";

export default function ManageTab() {
  const { t } = useTranslation("modules");
  const { data: formulas, isLoading, error } = useAllFormulas();
  const updateFormula = useUpdateFormula();
  const revertFormula = useRevertFormula();

  const [expandedKey, setExpandedKey] = useState<string | null>(null);
  const [editingKey, setEditingKey] = useState<string | null>(null);

  if (isLoading) {
    return <CenteredSpinner />;
  }

  if (error) {
    return (
      <div className="p-4 text-flare">
        {t("formulas.manage.error", "Failed to load formulas.")}
      </div>
    );
  }

  const grouped = groupByModule(formulas ?? []);

  return (
    <div className="space-y-6">
      {Object.entries(grouped).map(([moduleName, moduleFormulas]) => (
        <div key={moduleName} className="space-y-3">
          <ModuleSectionHeading name={moduleName} />

          <div className="space-y-2">
            {moduleFormulas.map((formula) => (
              <FormulaCard
                key={formula.key}
                formula={formula}
                isExpanded={expandedKey === formula.key}
                isEditing={editingKey === formula.key}
                onToggleExpand={() =>
                  setExpandedKey(
                    expandedKey === formula.key ? null : formula.key,
                  )
                }
                onToggleEdit={() =>
                  setEditingKey(
                    editingKey === formula.key ? null : formula.key,
                  )
                }
                onSave={(req) => {
                  updateFormula.mutate(
                    { key: formula.key, body: req },
                    {
                      onSuccess: () => {
                        setEditingKey(null);
                        toast.success(
                          t("formulas.manage.saved", "Formula updated."),
                        );
                      },
                      onError: () =>
                        toast.error(
                          t(
                            "formulas.manage.saveFailed",
                            "Failed to update formula.",
                          ),
                        ),
                    },
                  );
                }}
                onRevert={(targetVersion) => {
                  revertFormula.mutate(
                    { key: formula.key, targetVersion },
                    {
                      onSuccess: () =>
                        toast.success(
                          t(
                            "formulas.manage.reverted",
                            "Formula reverted to v{{version}}.",
                            { version: targetVersion },
                          ),
                        ),
                      onError: () =>
                        toast.error(
                          t(
                            "formulas.manage.revertFailed",
                            "Failed to revert.",
                          ),
                        ),
                    },
                  );
                }}
                isSaving={updateFormula.isPending}
              />
            ))}
          </div>
        </div>
      ))}

      {Object.keys(grouped).length === 0 && (
        <p className="py-8 text-center text-sm text-frost">
          {t("formulas.manage.empty", "No formulas found.")}
        </p>
      )}
    </div>
  );
}
