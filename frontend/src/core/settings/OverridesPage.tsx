import { useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { AnimatePresence, motion } from "motion/react";
import {
  Button,
  Card,
  Badge,
  LoadingSpinner,
  FormulaDisplay,
} from "@/shared/components";
import { ParameterSlider } from "@/features/formulas/components/ParameterSlider";
import {
  useUserOverrides,
  useModuleFormulas,
  useUpdateOverride,
  useDeleteOverride,
} from "@/features/formulas/hooks";
import type {
  UserFormulaOverrideResponse,
  FormulaResponse,
} from "@/api/types";
import type { ParameterSpec } from "@/features/formulas/types";

export default function OverridesPage() {
  const { t } = useTranslation("common");
  const { data: overrides, isLoading, error } = useUserOverrides();

  if (isLoading) {
    return (
      <div className="flex justify-center py-8">
        <LoadingSpinner size="md" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4 text-flare">
        {t("settings.overrides.error", "Failed to load your formula overrides.")}
      </div>
    );
  }

  const grouped = groupOverridesByModule(overrides ?? []);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-display text-xl font-semibold text-text-primary">
            {t("settings.overrides.title", "My Formula Overrides")}
          </h2>
          <p className="mt-1 text-sm text-text-secondary">
            {t(
              "settings.overrides.subtitle",
              "Manage your personalized formula parameters across all modules.",
            )}
          </p>
        </div>
        {overrides && overrides.length > 0 && (
          <Badge variant="info" size="md">
            {t("settings.overrides.count", "{{count}} override(s)", {
              count: overrides.length,
            })}
          </Badge>
        )}
      </div>

      {Object.entries(grouped).length === 0 ? (
        <Card>
          <p className="py-8 text-center text-sm text-frost">
            {t(
              "settings.overrides.empty",
              "No overrides yet. Adjust formula parameters in any module to create overrides.",
            )}
          </p>
        </Card>
      ) : (
        Object.entries(grouped).map(([moduleName, moduleOverrides]) => (
          <div key={moduleName} className="space-y-3">
            <h3 className="font-display text-sm font-semibold uppercase tracking-wider text-stellar">
              {moduleName.replace(/_/g, " ")}
            </h3>
            <div className="space-y-2">
              <AnimatePresence>
                {moduleOverrides.map((override) => (
                  <motion.div
                    key={override.id}
                    layout
                    exit={{ opacity: 0, height: 0 }}
                    transition={{ duration: 0.15 }}
                  >
                    <OverrideCard override={override} />
                  </motion.div>
                ))}
              </AnimatePresence>
            </div>
          </div>
        ))
      )}
    </div>
  );
}

// --- Override card with inline editing ---

interface OverrideCardProps {
  override: UserFormulaOverrideResponse;
}

function OverrideCard({ override }: OverrideCardProps) {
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

// --- Helpers ---

function groupOverridesByModule(
  overrides: UserFormulaOverrideResponse[],
): Record<string, UserFormulaOverrideResponse[]> {
  return overrides.reduce<Record<string, UserFormulaOverrideResponse[]>>(
    (acc, o) => {
      const mod = o.formula_key.split(".")[0] ?? "other";
      if (!acc[mod]) acc[mod] = [];
      acc[mod].push(o);
      return acc;
    },
    {},
  );
}
