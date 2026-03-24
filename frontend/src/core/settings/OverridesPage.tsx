import { useTranslation } from "react-i18next";
import { AnimatePresence, motion } from "motion/react";
import {
  Badge,
  Card,
  CenteredSpinner,
} from "@/shared/components";
import ModuleSectionHeading from "@/features/formulas/components/ModuleSectionHeading";
import { useUserOverrides } from "@/features/formulas/hooks";
import type { UserFormulaOverrideResponse } from "@/api/types";
import { OverrideCard } from "./OverrideCard";

export default function OverridesPage() {
  const { t } = useTranslation("common");
  const { data: overrides, isLoading, error } = useUserOverrides();

  if (isLoading) {
    return <CenteredSpinner />;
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
            <ModuleSectionHeading name={moduleName} />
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
