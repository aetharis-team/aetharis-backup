import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { Button } from "@/shared/components";
import FormulaDisplay from "@/features/formulas/components/FormulaDisplay";
import { useAllFormulas } from "@/features/formulas/hooks";
import { groupByModule } from "@/features/formulas/utils";
import ModuleSectionHeading from "@/features/formulas/components/ModuleSectionHeading";

export default function FormulasTab() {
  const { t } = useTranslation("admin");
  const { data: formulas, isLoading, error } = useAllFormulas();

  if (isLoading) {
    return <div className="p-4 text-text-secondary">{t("formulas.loadingFormulas")}</div>;
  }

  if (error) {
    return <div className="p-4 text-flare">{t("formulas.errorLoadingFormulas")}</div>;
  }

  const formulaList = formulas ?? [];
  const grouped = groupByModule(formulaList);
  const moduleNames = Object.keys(grouped).sort();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="text-sm text-text-secondary">
          {t("formulas.formulaCount", { count: formulaList.length, modules: moduleNames.length })}
        </div>
        <Link to="/modules/formulas">
          <Button variant="secondary" size="sm">
            {t("formulas.openFullEditor", "Open full editor")}
          </Button>
        </Link>
      </div>

      {moduleNames.map((module) => (
        <div key={module}>
          <div className="mb-2">
            <ModuleSectionHeading name={module} />
          </div>
          <div className="space-y-2">
            {grouped[module]!.map((f) => (
              <div
                key={f.key}
                className="rounded-lg border border-graphite bg-obsidian px-4 py-3"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <span className="font-display text-sm font-semibold text-text-primary">
                      {f.name}
                    </span>
                    <span className="ml-2 text-xs text-frost">v{f.version}</span>
                    {f.category && (
                      <span className="ml-2 rounded bg-slate px-1.5 py-0.5 text-xs text-frost">
                        {f.category}
                      </span>
                    )}
                  </div>
                  <span className="font-data text-xs text-text-secondary">
                    {f.key}
                  </span>
                </div>
                {f.latex && (
                  <div className="mt-2">
                    <FormulaDisplay latex={f.latex} />
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
