import { useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import {
  Button,
  Card,
  LoadingSpinner,
  FormulaDisplay,
} from "@/shared/components";
import { useAllFormulas, usePreviewFormula } from "@/features/formulas/hooks";
import type { FormulaResponse } from "@/features/formulas/types";

export default function PreviewTab() {
  const { t } = useTranslation("modules");
  const { data: formulas, isLoading: loadingFormulas } = useAllFormulas();
  const previewMutation = usePreviewFormula();

  const [selectedKey, setSelectedKey] = useState<string>("");
  const [variables, setVariables] = useState<Record<string, string>>({});
  const [expressionOverride, setExpressionOverride] = useState("");

  const selectedFormula = formulas?.find(
    (f: FormulaResponse) => f.key === selectedKey,
  );

  function handleSelectFormula(key: string) {
    setSelectedKey(key);
    setExpressionOverride("");

    const formula = formulas?.find((f: FormulaResponse) => f.key === key);
    if (formula?.parameters) {
      const initial: Record<string, string> = {};
      for (const [name, spec] of Object.entries(formula.parameters)) {
        initial[name] = String(
          (spec as { default?: number }).default ?? 0,
        );
      }
      setVariables(initial);
    } else {
      setVariables({});
    }
  }

  function handleEvaluate() {
    if (!selectedKey) return;

    const numericVars: Record<string, number> = {};
    for (const [k, v] of Object.entries(variables)) {
      numericVars[k] = parseFloat(v) || 0;
    }

    previewMutation.mutate(
      {
        key: selectedKey,
        body: {
          variables: numericVars,
          expression_override: expressionOverride || undefined,
        },
      },
      {
        onError: () =>
          toast.error(
            t("formulas.preview.evalFailed", "Evaluation failed."),
          ),
      },
    );
  }

  if (loadingFormulas) {
    return (
      <div className="flex justify-center py-8">
        <LoadingSpinner size="md" />
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      {/* Left: inputs */}
      <div className="space-y-4">
        {/* Formula selector */}
        <Card>
          <label className="text-xs font-semibold uppercase tracking-wider text-frost">
            {t("formulas.preview.selectFormula", "Select formula")}
          </label>
          <select
            value={selectedKey}
            onChange={(e) => handleSelectFormula(e.target.value)}
            className="mt-2 w-full rounded border border-graphite bg-void px-3 py-2 text-sm text-text-primary outline-none focus:border-stellar"
          >
            <option value="">
              {t("formulas.preview.placeholder", "-- Choose a formula --")}
            </option>
            {formulas?.map((f: FormulaResponse) => (
              <option key={f.key} value={f.key}>
                {f.name ?? f.key}
              </option>
            ))}
          </select>
        </Card>

        {/* Expression display + override */}
        {selectedFormula && (
          <Card>
            <div className="space-y-3">
              {selectedFormula.latex && (
                <div>
                  <span className="text-xs text-frost">
                    {t("formulas.preview.currentFormula", "Current formula")}
                  </span>
                  <div className="mt-1 rounded bg-void p-3">
                    <FormulaDisplay latex={selectedFormula.latex} />
                  </div>
                </div>
              )}

              <div>
                <span className="text-xs text-frost">
                  {t(
                    "formulas.preview.expressionOverride",
                    "Expression override (admin)",
                  )}
                </span>
                <input
                  type="text"
                  value={expressionOverride}
                  onChange={(e) => setExpressionOverride(e.target.value)}
                  placeholder={selectedFormula.expression}
                  className="mt-1 w-full rounded border border-graphite bg-void px-3 py-2 font-data text-xs text-text-primary outline-none focus:border-stellar"
                />
              </div>
            </div>
          </Card>
        )}

        {/* Variable inputs */}
        {selectedFormula && Object.keys(variables).length > 0 && (
          <Card>
            <span className="text-xs font-semibold uppercase tracking-wider text-frost">
              {t("formulas.preview.variables", "Variables")}
            </span>
            <div className="mt-2 space-y-2">
              {Object.entries(variables).map(([name, value]) => {
                const spec = selectedFormula.parameters?.[name] as
                  | { min?: number; max?: number; step?: number; unit?: string }
                  | undefined;
                return (
                  <div key={name} className="flex items-center gap-3">
                    <label className="w-32 font-data text-xs text-text-secondary">
                      {name}
                      {spec?.unit && (
                        <span className="ml-1 text-frost">({spec.unit})</span>
                      )}
                    </label>
                    <input
                      type="number"
                      value={value}
                      onChange={(e) =>
                        setVariables((prev) => ({
                          ...prev,
                          [name]: e.target.value,
                        }))
                      }
                      min={spec?.min}
                      max={spec?.max}
                      step={spec?.step ?? 0.1}
                      className="w-full rounded border border-graphite bg-void px-3 py-1.5 font-data text-xs text-text-primary outline-none focus:border-stellar"
                    />
                  </div>
                );
              })}
            </div>
          </Card>
        )}

        {/* Evaluate button */}
        {selectedKey && (
          <Button
            variant="primary"
            size="md"
            isLoading={previewMutation.isPending}
            onClick={handleEvaluate}
          >
            {t("formulas.preview.evaluate", "Evaluate")}
          </Button>
        )}
      </div>

      {/* Right: result */}
      <div>
        <Card>
          <span className="text-xs font-semibold uppercase tracking-wider text-frost">
            {t("formulas.preview.result", "Result")}
          </span>

          {previewMutation.data ? (
            <div className="mt-4 space-y-4">
              {/* Result value */}
              <div className="rounded bg-void p-4 text-center">
                <span className="font-data text-3xl font-semibold text-stellar">
                  {typeof previewMutation.data.result === "number"
                    ? previewMutation.data.result.toFixed(6)
                    : String(previewMutation.data.result)}
                </span>
              </div>

              {/* Expression used */}
              <div>
                <span className="text-xs text-frost">
                  {t("formulas.preview.expressionUsed", "Expression used")}
                </span>
                <p className="mt-1 rounded bg-void px-3 py-2 font-data text-xs text-text-primary">
                  {previewMutation.data.expression}
                </p>
              </div>

              {/* Variables used */}
              <div>
                <span className="text-xs text-frost">
                  {t("formulas.preview.variablesUsed", "Variables")}
                </span>
                <div className="mt-1 flex flex-wrap gap-2">
                  {Object.entries(
                    previewMutation.data.variables as Record<string, number>,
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
          ) : previewMutation.isError ? (
            <div className="mt-4 rounded bg-flare/10 p-4 text-sm text-flare">
              {t(
                "formulas.preview.evalError",
                "Evaluation failed. Check expression and variables.",
              )}
            </div>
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
    </div>
  );
}
