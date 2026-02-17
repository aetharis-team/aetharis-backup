import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useAllFormulas, useFormulaVersions, useUpdateFormula, useRevertFormula } from "@/api/hooks/useAdminFormulas";
import { FormulaDisplay } from "@/shared/components";
import type { FormulaResponse } from "@/api/formulas";

function groupByModule(formulas: FormulaResponse[]): Record<string, FormulaResponse[]> {
  const groups: Record<string, FormulaResponse[]> = {};
  for (const f of formulas) {
    const list = groups[f.module] ?? [];
    list.push(f);
    groups[f.module] = list;
  }
  return groups;
}

function FormulaVersionsPanel({ formulaKey }: { formulaKey: string }) {
  const { t } = useTranslation("admin");
  const { data, isLoading } = useFormulaVersions(formulaKey);
  const revertMutation = useRevertFormula();

  if (isLoading) return <div className="text-xs text-text-secondary">{t("formulas.loadingVersions")}</div>;
  if (!data || data.versions.length === 0) return <div className="text-xs text-text-secondary">{t("formulas.noVersionHistory")}</div>;

  return (
    <div className="space-y-1">
      <div className="text-xs font-semibold text-text-secondary">
        {t("formulas.versionHistory", { version: data.current_version })}
      </div>
      {data.versions.map((v) => (
        <div
          key={v.id}
          className="flex items-center justify-between rounded border border-graphite bg-void px-2 py-1 text-xs"
        >
          <span className="text-text-primary">
            v{v.version} - {v.change_summary || t("formulas.initial")}
          </span>
          <span className="text-text-secondary">
            {new Date(v.created_at).toLocaleDateString()}
          </span>
          {v.version !== data.current_version && (
            <button
              type="button"
              onClick={() => revertMutation.mutate({ key: formulaKey, targetVersion: v.version })}
              disabled={revertMutation.isPending}
              className="ml-2 rounded bg-caution/20 px-2 py-0.5 text-xs text-caution hover:bg-caution/30"
            >
              {t("formulas.revert")}
            </button>
          )}
        </div>
      ))}
    </div>
  );
}

function FormulaCard({ formula }: { formula: FormulaResponse }) {
  const { t } = useTranslation("admin");
  const [expanded, setExpanded] = useState(false);
  const [editing, setEditing] = useState(false);
  const [expression, setExpression] = useState(formula.expression);
  const [latex, setLatex] = useState(formula.latex);
  const [changeSummary, setChangeSummary] = useState("");
  const updateMutation = useUpdateFormula();

  function handleSave() {
    updateMutation.mutate(
      {
        key: formula.key,
        body: { expression, latex, change_summary: changeSummary },
      },
      {
        onSuccess: () => {
          setEditing(false);
          setChangeSummary("");
        },
      },
    );
  }

  return (
    <div className="rounded-lg border border-graphite bg-obsidian p-4">
      <div className="flex items-start justify-between">
        <div>
          <h4 className="font-display text-sm font-semibold text-text-primary">
            {formula.name}
          </h4>
          <p className="text-xs text-text-secondary">{formula.description}</p>
          <div className="mt-1 flex gap-2">
            <span className="rounded bg-slate px-1.5 py-0.5 text-xs text-frost">
              {formula.category}
            </span>
            <span className="rounded bg-slate px-1.5 py-0.5 text-xs text-frost">
              v{formula.version}
            </span>
            {formula.is_system && (
              <span className="rounded bg-stellar/20 px-1.5 py-0.5 text-xs text-stellar">
                {t("formulas.system")}
              </span>
            )}
          </div>
        </div>
        <button
          type="button"
          onClick={() => setExpanded(!expanded)}
          className="text-xs text-frost hover:text-text-primary"
        >
          {expanded ? t("formulas.collapse") : t("formulas.expand")}
        </button>
      </div>

      <FormulaDisplay latex={formula.latex} className="mt-2" />

      {expanded && (
        <div className="mt-3 space-y-3 border-t border-graphite pt-3">
          <div>
            <div className="text-xs font-semibold text-text-secondary">{t("formulas.expression")}</div>
            {editing ? (
              <div className="mt-1 space-y-2">
                <textarea
                  value={expression}
                  onChange={(e) => setExpression(e.target.value)}
                  className="w-full rounded border border-graphite bg-void p-2 font-data text-xs text-text-primary"
                  rows={2}
                  aria-label={t("formulas.expression")}
                />
                <div className="text-xs font-semibold text-text-secondary">{t("formulas.latex")}</div>
                <textarea
                  value={latex}
                  onChange={(e) => setLatex(e.target.value)}
                  className="w-full rounded border border-graphite bg-void p-2 font-data text-xs text-text-primary"
                  rows={2}
                  aria-label={t("formulas.latex")}
                />
                <div className="text-xs font-semibold text-text-secondary">{t("formulas.changeSummary")}</div>
                <input
                  value={changeSummary}
                  onChange={(e) => setChangeSummary(e.target.value)}
                  className="w-full rounded border border-graphite bg-void px-2 py-1 font-data text-xs text-text-primary"
                  placeholder={t("formulas.changeSummaryPlaceholder")}
                  aria-label={t("formulas.changeSummary")}
                />
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={handleSave}
                    disabled={updateMutation.isPending}
                    className="rounded bg-stellar px-3 py-1 text-xs font-semibold text-void disabled:opacity-40"
                  >
                    {t("formulas.save")}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setEditing(false);
                      setExpression(formula.expression);
                      setLatex(formula.latex);
                      setChangeSummary("");
                    }}
                    className="rounded border border-graphite px-3 py-1 text-xs text-frost hover:bg-graphite"
                  >
                    {t("formulas.cancel")}
                  </button>
                </div>
              </div>
            ) : (
              <div className="mt-1 flex items-center justify-between">
                <code className="font-data text-xs text-text-primary">{formula.expression}</code>
                <button
                  type="button"
                  onClick={() => setEditing(true)}
                  className="rounded border border-graphite px-2 py-0.5 text-xs text-frost hover:bg-graphite"
                >
                  {t("formulas.edit")}
                </button>
              </div>
            )}
          </div>

          <FormulaVersionsPanel formulaKey={formula.key} />
        </div>
      )}
    </div>
  );
}

export default function FormulasTab() {
  const { t } = useTranslation("admin");
  const { data, isLoading, error } = useAllFormulas();

  if (isLoading) {
    return <div className="p-4 text-text-secondary">{t("formulas.loadingFormulas")}</div>;
  }

  if (error) {
    return <div className="p-4 text-flare">{t("formulas.errorLoadingFormulas")}</div>;
  }

  const formulas = data?.formulas ?? [];
  const grouped = groupByModule(formulas);
  const moduleNames = Object.keys(grouped).sort();

  return (
    <div className="space-y-6">
      <div className="text-sm text-text-secondary">
        {t("formulas.formulaCount", { count: formulas.length, modules: moduleNames.length })}
      </div>

      {moduleNames.map((module) => (
        <div key={module}>
          <h3 className="mb-2 font-display text-sm font-semibold text-stellar uppercase tracking-wider">
            {module.replace(/_/g, " ")}
          </h3>
          <div className="space-y-3">
            {grouped[module]!.map((f) => (
              <FormulaCard key={f.key} formula={f} />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
