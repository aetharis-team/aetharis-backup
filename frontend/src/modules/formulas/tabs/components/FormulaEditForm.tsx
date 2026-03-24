import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button, FormulaDisplay } from "@/shared/components";
import type {
  FormulaResponse,
  FormulaUpdateRequest,
} from "@/api/types";

export interface FormulaEditFormProps {
  formula: FormulaResponse;
  onSave: (req: FormulaUpdateRequest) => void;
  onCancel: () => void;
  isSaving: boolean;
}

export default function FormulaEditForm({
  formula,
  onSave,
  onCancel,
  isSaving,
}: FormulaEditFormProps) {
  const { t } = useTranslation("modules");
  const [expression, setExpression] = useState(formula.expression);
  const [latex, setLatex] = useState(formula.latex ?? "");
  const [changeSummary, setChangeSummary] = useState("");

  return (
    <div className="space-y-3 rounded border border-graphite bg-slate p-4">
      <div>
        <label className="text-xs text-frost">
          {t("formulas.edit.expression", "Expression")}
        </label>
        <textarea
          value={expression}
          onChange={(e) => setExpression(e.target.value)}
          className="mt-1 w-full rounded border border-graphite bg-void px-3 py-2 font-data text-xs text-text-primary outline-none focus:border-stellar"
          rows={2}
        />
      </div>

      <div>
        <label className="text-xs text-frost">
          {t("formulas.edit.latex", "LaTeX")}
        </label>
        <textarea
          value={latex}
          onChange={(e) => setLatex(e.target.value)}
          className="mt-1 w-full rounded border border-graphite bg-void px-3 py-2 font-data text-xs text-text-primary outline-none focus:border-stellar"
          rows={2}
        />
        {latex && (
          <div className="mt-2 rounded bg-void p-2">
            <FormulaDisplay latex={latex} />
          </div>
        )}
      </div>

      <div>
        <label className="text-xs text-frost">
          {t("formulas.edit.changeSummary", "Change summary")}
        </label>
        <input
          type="text"
          value={changeSummary}
          onChange={(e) => setChangeSummary(e.target.value)}
          className="mt-1 w-full rounded border border-graphite bg-void px-3 py-2 text-xs text-text-primary outline-none focus:border-stellar"
          placeholder={t(
            "formulas.edit.changeSummaryPlaceholder",
            "What changed?",
          )}
        />
      </div>

      <div className="flex gap-2">
        <Button
          variant="primary"
          size="sm"
          isLoading={isSaving}
          onClick={() =>
            onSave({
              expression,
              latex: latex || undefined,
              change_summary: changeSummary,
            })
          }
        >
          {t("formulas.edit.save", "Save")}
        </Button>
        <Button variant="ghost" size="sm" onClick={onCancel}>
          {t("formulas.edit.cancel", "Cancel")}
        </Button>
      </div>
    </div>
  );
}
