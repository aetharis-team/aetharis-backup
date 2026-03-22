import { useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  useModuleFormulas,
  useUserOverrides,
  useUpdateOverride,
  useDeleteOverride,
} from "../hooks";
import type { ParameterSpec } from "../types";
import FormulaDisplay from "./FormulaDisplay";
import { ParameterSlider } from "./ParameterSlider";

interface FormulaData {
  key: string;
  name: string;
  description: string;
  expression: string;
  parameters: Record<string, ParameterSpec>;
  latex: string;
  category: string;
}

interface FormulaParameterPanelProps {
  module: string;
}

export default function FormulaParameterPanel({ module }: FormulaParameterPanelProps) {
  const { t } = useTranslation("common");
  const { data: formulas, isLoading, error } = useModuleFormulas(module);
  const { data: overrides } = useUserOverrides();
  const updateOverride = useUpdateOverride();
  const deleteOverride = useDeleteOverride();

  const [localOverrides, setLocalOverrides] = useState<
    Record<string, Record<string, number>>
  >({});

  const overrideMap = useMemo(() => {
    const map: Record<string, Record<string, number>> = {};
    if (overrides) {
      for (const o of overrides) {
        map[o.formula_key] = o.parameters as Record<string, number>;
      }
    }
    return map;
  }, [overrides]);

  const getParamValue = useCallback(
    (formulaKey: string, paramName: string, spec: ParameterSpec): number => {
      return (
        localOverrides[formulaKey]?.[paramName] ??
        overrideMap[formulaKey]?.[paramName] ??
        spec.default ??
        0
      );
    },
    [localOverrides, overrideMap],
  );

  const handleParamChange = useCallback(
    (formulaKey: string, paramName: string, value: number) => {
      setLocalOverrides((prev) => ({
        ...prev,
        [formulaKey]: { ...prev[formulaKey], [paramName]: value },
      }));
    },
    [],
  );

  const handleSave = useCallback(
    (formula: FormulaData) => {
      const params: Record<string, number> = {};
      for (const [name, spec] of Object.entries(formula.parameters)) {
        params[name] = getParamValue(formula.key, name, spec);
      }
      updateOverride.mutate(
        { key: formula.key, parameters: params },
        {
          onSuccess: () => {
            setLocalOverrides((prev) => {
              const next = { ...prev };
              delete next[formula.key];
              return next;
            });
          },
        },
      );
    },
    [getParamValue, updateOverride],
  );

  const handleReset = useCallback(
    (formulaKey: string) => {
      deleteOverride.mutate(formulaKey);
      setLocalOverrides((prev) => {
        const next = { ...prev };
        delete next[formulaKey];
        return next;
      });
    },
    [deleteOverride],
  );

  if (isLoading) {
    return <div className="p-4 text-text-secondary">{t("formulas.loading")}</div>;
  }

  if (error) {
    return <div className="p-4 text-flare">{t("formulas.error")}</div>;
  }

  const formulaList = (formulas ?? []) as FormulaData[];

  if (formulaList.length === 0) {
    return <div className="p-4 text-text-secondary">{t("formulas.empty")}</div>;
  }

  return (
    <div className="space-y-6">
      {formulaList.map((formula) => {
        const hasLocalChanges = formula.key in localOverrides;
        const hasServerOverride = formula.key in overrideMap;

        return (
          <div
            key={formula.key}
            className="rounded-lg border border-graphite bg-obsidian p-4"
          >
            <div className="mb-2">
              <h3 className="font-display text-sm font-semibold text-text-primary">
                {formula.name}
              </h3>
              <p className="text-xs text-text-secondary">{formula.description}</p>
            </div>

            <FormulaDisplay latex={formula.latex} className="mb-3" />

            <div className="space-y-1">
              {Object.entries(formula.parameters).map(([name, spec]) => (
                <ParameterSlider
                  key={name}
                  label={name}
                  value={getParamValue(formula.key, name, spec)}
                  defaultValue={spec.default ?? 0}
                  min={spec.min ?? 0}
                  max={spec.max ?? 100}
                  step={spec.step ?? 0.1}
                  unit={spec.unit}
                  color={spec.color}
                  onChange={(v) => handleParamChange(formula.key, name, v)}
                />
              ))}
            </div>

            <div className="mt-3 flex items-center gap-2">
              <button
                type="button"
                onClick={() => handleSave(formula)}
                disabled={!hasLocalChanges || updateOverride.isPending}
                className="rounded bg-stellar px-3 py-1 text-xs font-semibold text-void disabled:opacity-40"
              >
                {t("actions.save")}
              </button>

              {hasServerOverride && (
                <button
                  type="button"
                  onClick={() => handleReset(formula.key)}
                  className="rounded border border-graphite px-3 py-1 text-xs text-frost hover:bg-graphite"
                >
                  {t("formulas.resetToGlobal")}
                </button>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
