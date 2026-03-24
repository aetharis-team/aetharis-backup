import { useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import {
  Button,
  Card,
  CenteredSpinner,
  FormulaDisplay,
} from "@/shared/components";
import { useAllFormulas, usePreviewFormula } from "@/features/formulas/hooks";
import FormulaSelector from "@/features/formulas/components/FormulaSelector";
import PreviewResultPanel from "./components/PreviewResultPanel";
import type { FormulaResponse } from "@/api/types";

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
    return <CenteredSpinner />;
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      {/* Left: inputs */}
      <div className="space-y-4">
        {/* Formula selector */}
        <FormulaSelector
          formulas={formulas ?? []}
          value={selectedKey}
          onChange={handleSelectFormula}
          label={t("formulas.preview.selectFormula", "Select formula")}
          placeholder={t("formulas.preview.placeholder", "-- Choose a formula --")}
        />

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
      <PreviewResultPanel
        data={previewMutation.data}
        isError={previewMutation.isError}
      />
    </div>
  );
}
