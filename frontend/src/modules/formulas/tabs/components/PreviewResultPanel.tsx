import { useTranslation } from "react-i18next";
import { Card, QueryErrorAlert } from "@/shared/components";
import type { FormulaPreviewResponse } from "@/api/types";

interface PreviewResultPanelProps {
  data: FormulaPreviewResponse | undefined;
  isError: boolean;
}

export default function PreviewResultPanel({
  data,
  isError,
}: PreviewResultPanelProps) {
  const { t } = useTranslation("modules");

  return (
    <div>
      <Card>
        <span className="text-xs font-semibold uppercase tracking-wider text-frost">
          {t("formulas.preview.result", "Result")}
        </span>

        {data ? (
          <div className="mt-4 space-y-4">
            <div className="rounded bg-void p-4 text-center">
              <span className="font-data text-3xl font-semibold text-stellar">
                {typeof data.result === "number"
                  ? data.result.toFixed(6)
                  : String(data.result)}
              </span>
            </div>

            <div>
              <span className="text-xs text-frost">
                {t("formulas.preview.expressionUsed", "Expression used")}
              </span>
              <p className="mt-1 rounded bg-void px-3 py-2 font-data text-xs text-text-primary">
                {data.expression}
              </p>
            </div>

            <div>
              <span className="text-xs text-frost">
                {t("formulas.preview.variablesUsed", "Variables")}
              </span>
              <div className="mt-1 flex flex-wrap gap-2">
                {Object.entries(
                  data.variables as Record<string, number>,
                ).map(([k, v]) => (
                  <span
                    key={k}
                    className="rounded bg-slate px-2 py-1 font-data text-xs text-text-secondary"
                  >
                    {k}={v}
                  </span>
                ))}
              </div>
            </div>
          </div>
        ) : isError ? (
          <QueryErrorAlert className="mt-4">
            {t(
              "formulas.preview.evalError",
              "Evaluation failed. Check expression and variables.",
            )}
          </QueryErrorAlert>
        ) : (
          <p className="mt-4 text-center text-sm text-frost">
            {t(
              "formulas.preview.noResult",
              "Select a formula and evaluate to see the result.",
            )}
          </p>
        )}
      </Card>
    </div>
  );
}
