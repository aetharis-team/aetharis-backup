import { useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import {
  Button,
  Card,
  FormulaDisplay,
} from "@/shared/components";
import { ParameterSlider } from "@/features/formulas/components/ParameterSlider";
import {
  useModuleFormulas,
  useUpdateOverride,
  useDeleteOverride,
} from "@/features/formulas/hooks";
import type {
  UserFormulaOverrideResponse,
  FormulaResponse,
} from "@/api/types";
import type { ParameterSpec } from "@/features/formulas/types";

interface OverrideCardProps {
  override: UserFormulaOverrideResponse;
}

export function OverrideCard({ override }: OverrideCardProps) {
  const { t } = useTranslation("common");
  const [isEditing, setIsEditing] = useState(false);
  const deleteOverride = useDeleteOverride();
  const [localParams, setLocalParams] = useState<Record<string, number>>(
    () => {
      const params: Record<string, number> = {};
      for (const [k, v] of Object.entries(override.parameters)) {
        params[k] = typeof v === "number" ? v : 0;
      }
      return params;
    },
  );

  const updateOverride = useUpdateOverride();

  // Extract module from formula_key (e.g., "launch_risk.drag_coefficient" -> "launch_risk")
  const formulaModule = override.formula_key.split(".")[0] ?? "other";
  const { data: moduleFormulas } = useModuleFormulas(formulaModule);

  // Find the base formula to get parameter specs
  const baseFormula = moduleFormulas?.find(
    (f: FormulaResponse) => f.key === override.formula_key,
  );

  function handleSave() {
    updateOverride.mutate(
      { key: override.formula_key, parameters: localParams },
      {
        onSuccess: () => {
          setIsEditing(false);
          toast.success(t("settings.overrides.saved", "Override updated."));
        },
        onError: () =>
          toast.error(
            t("settings.overrides.saveFailed", "Failed to update override."),
          ),
      },
    );
  }

  function handleReset(paramName: string) {
    if (!baseFormula?.parameters) return;
    const spec = baseFormula.parameters[paramName] as ParameterSpec | undefined;
    if (spec) {
      setLocalParams((prev) => ({ ...prev, [paramName]: spec.default ?? 0 }));
    }
  }

  return (
    <Card>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="font-data text-sm text-text-primary">
            {baseFormula?.name ?? override.formula_key}
          </span>
          {baseFormula?.latex && (
            <div className="max-w-xs">
              <FormulaDisplay latex={baseFormula.latex} inline />
            </div>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant={isEditing ? "primary" : "secondary"}
            size="sm"
            onClick={isEditing ? handleSave : () => setIsEditing(true)}
            isLoading={updateOverride.isPending}
          >
            {isEditing
              ? t("settings.overrides.save", "Save")
              : t("settings.overrides.edit", "Edit")}
          </Button>
          {isEditing && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setIsEditing(false);
                // Reset local state to server values
                const params: Record<string, number> = {};
                for (const [k, v] of Object.entries(override.parameters)) {
                  params[k] = typeof v === "number" ? v : 0;
                }
                setLocalParams(params);
              }}
            >
              {t("settings.overrides.cancel", "Cancel")}
            </Button>
          )}
          <Button
            variant="danger"
            size="sm"
            onClick={() => {
              deleteOverride.mutate(override.formula_key, {
                onSuccess: () =>
                  toast.success(
                    t("settings.overrides.deleted", "Override removed."),
                  ),
                onError: () =>
                  toast.error(
                    t(
                      "settings.overrides.deleteFailed",
                      "Failed to remove override.",
                    ),
                  ),
              });
            }}
            isLoading={deleteOverride.isPending}
          >
            {t("settings.overrides.delete", "Delete")}
          </Button>
        </div>
      </div>

      {/* Parameters */}
      <div className="mt-3 space-y-2">
        {Object.entries(localParams).map(([paramName, value]) => {
          const spec = baseFormula?.parameters?.[paramName] as
            | ParameterSpec
            | undefined;
          const defaultVal = spec?.default ?? 0;
          const isModified = value !== defaultVal;

          return (
            <div key={paramName} className="flex items-center gap-3">
              {isEditing ? (
                <div className="flex-1">
                  <ParameterSlider
                    label={paramName}
                    value={value}
                    defaultValue={defaultVal}
                    min={spec?.min ?? 0}
                    max={spec?.max ?? 100}
                    step={spec?.step ?? 0.1}
                    unit={spec?.unit}
                    onChange={(v) =>
                      setLocalParams((prev) => ({ ...prev, [paramName]: v }))
                    }
                    onReset={() => handleReset(paramName)}
                  />
                </div>
              ) : (
                <div className="flex flex-1 items-center justify-between rounded bg-void px-3 py-2">
                  <span className="font-data text-xs text-text-secondary">
                    {paramName}
                    {spec?.unit && (
                      <span className="ml-1 text-frost">({spec.unit})</span>
                    )}
                  </span>
                  <span
                    className={`font-data text-xs font-semibold ${isModified ? "text-stellar" : "text-text-primary"}`}
                  >
                    {value}
                    {isModified && (
                      <span className="ml-2 text-frost">
                        (default: {defaultVal})
                      </span>
                    )}
                  </span>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Metadata */}
      <div className="mt-2 flex gap-4 text-xs text-text-tertiary">
        <span>
          {t("settings.overrides.updated", "Updated:")}{" "}
          {new Date(override.updated_at ?? override.created_at).toLocaleDateString()}
        </span>
      </div>
    </Card>
  );
}
