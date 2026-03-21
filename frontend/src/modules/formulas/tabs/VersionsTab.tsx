import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Badge, Card, LoadingSpinner } from "@/shared/components";
import { useAllFormulas, useFormulaVersions } from "@/features/formulas/hooks";
import type { FormulaResponse, FormulaVersionResponse } from "@/features/formulas/types";

export default function VersionsTab() {
  const { t } = useTranslation("modules");
  const { data: formulas, isLoading } = useAllFormulas();
  const [selectedKey, setSelectedKey] = useState<string>("");

  const { data: versionsData, isLoading: loadingVersions } =
    useFormulaVersions(selectedKey, selectedKey !== "");

  if (isLoading) {
    return (
      <div className="flex justify-center py-8">
        <LoadingSpinner size="md" />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Formula selector */}
      <Card>
        <label className="text-xs font-semibold uppercase tracking-wider text-frost">
          {t("formulas.versions.selectFormula", "Select formula")}
        </label>
        <select
          value={selectedKey}
          onChange={(e) => setSelectedKey(e.target.value)}
          className="mt-2 w-full rounded border border-graphite bg-void px-3 py-2 text-sm text-text-primary outline-none focus:border-stellar"
        >
          <option value="">
            {t(
              "formulas.versions.allFormulas",
              "-- Choose a formula to view history --",
            )}
          </option>
          {formulas?.map((f: FormulaResponse) => (
            <option key={f.key} value={f.key}>
              {f.name ?? f.key} (v{f.version})
            </option>
          ))}
        </select>
      </Card>

      {/* Version timeline */}
      {selectedKey && (
        <Card>
          <div className="flex items-center justify-between">
            <span className="font-display text-sm font-semibold text-text-primary">
              {t("formulas.versions.history", "Version history")}
            </span>
            {versionsData && (
              <Badge variant="info" size="sm">
                {t("formulas.versions.current", "Current: v{{version}}", {
                  version: versionsData.current_version,
                })}
              </Badge>
            )}
          </div>

          {loadingVersions ? (
            <div className="flex justify-center py-4">
              <LoadingSpinner size="sm" />
            </div>
          ) : (
            <div className="mt-4 space-y-0">
              {versionsData?.versions.map(
                (v: FormulaVersionResponse, idx: number) => (
                  <div key={v.id} className="relative flex gap-4 pb-4">
                    {/* Timeline line */}
                    {idx < (versionsData?.versions.length ?? 0) - 1 && (
                      <div className="absolute left-[7px] top-5 h-full w-px bg-graphite" />
                    )}
                    {/* Timeline dot */}
                    <div
                      className={`relative mt-1.5 h-4 w-4 shrink-0 rounded-full border-2 ${
                        v.version === versionsData?.current_version
                          ? "border-stellar bg-stellar/30"
                          : "border-graphite bg-void"
                      }`}
                    />
                    {/* Content */}
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="font-data text-sm font-semibold text-text-primary">
                          v{v.version}
                        </span>
                        {v.version === versionsData?.current_version && (
                          <Badge variant="success" size="sm">
                            {t("formulas.versions.currentLabel", "current")}
                          </Badge>
                        )}
                        <span className="text-xs text-text-tertiary">
                          {new Date(v.created_at).toLocaleString()}
                        </span>
                      </div>
                      {v.change_summary && (
                        <p className="mt-1 text-xs text-text-secondary">
                          {v.change_summary}
                        </p>
                      )}
                      {/* Expression diff preview */}
                      <p className="mt-1 truncate rounded bg-void px-2 py-1 font-data text-xs text-frost">
                        {v.expression}
                      </p>
                    </div>
                  </div>
                ),
              )}
              {(!versionsData?.versions ||
                versionsData.versions.length === 0) && (
                <p className="py-4 text-center text-sm text-frost">
                  {t("formulas.versions.empty", "No version history.")}
                </p>
              )}
            </div>
          )}
        </Card>
      )}

      {!selectedKey && (
        <p className="py-8 text-center text-sm text-frost">
          {t(
            "formulas.versions.selectPrompt",
            "Select a formula to view its version history.",
          )}
        </p>
      )}
    </div>
  );
}
