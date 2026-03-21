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
import {
  useAllFormulas,
  useFormulaVersions,
  useUpdateFormula,
  useRevertFormula,
} from "@/features/formulas/hooks";
import type {
  FormulaResponse,
  FormulaUpdateRequest,
  FormulaVersionResponse,
} from "@/features/formulas/types";

export default function ManageTab() {
  const { t } = useTranslation("modules");
  const { data: formulas, isLoading, error } = useAllFormulas();
  const updateFormula = useUpdateFormula();
  const revertFormula = useRevertFormula();

  const [expandedKey, setExpandedKey] = useState<string | null>(null);
  const [editingKey, setEditingKey] = useState<string | null>(null);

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
        {t("formulas.manage.error", "Failed to load formulas.")}
      </div>
    );
  }

  const grouped = groupByModule(formulas ?? []);

  return (
    <div className="space-y-6">
      {Object.entries(grouped).map(([moduleName, moduleFormulas]) => (
        <div key={moduleName} className="space-y-3">
          <h3 className="font-display text-sm font-semibold uppercase tracking-wider text-stellar">
            {moduleName.replace(/_/g, " ")}
          </h3>

          <div className="space-y-2">
            {moduleFormulas.map((formula) => (
              <FormulaCard
                key={formula.key}
                formula={formula}
                isExpanded={expandedKey === formula.key}
                isEditing={editingKey === formula.key}
                onToggleExpand={() =>
                  setExpandedKey(
                    expandedKey === formula.key ? null : formula.key,
                  )
                }
                onToggleEdit={() =>
                  setEditingKey(
                    editingKey === formula.key ? null : formula.key,
                  )
                }
                onSave={(req) => {
                  updateFormula.mutate(
                    { key: formula.key, body: req },
                    {
                      onSuccess: () => {
                        setEditingKey(null);
                        toast.success(
                          t("formulas.manage.saved", "Formula updated."),
                        );
                      },
                      onError: () =>
                        toast.error(
                          t(
                            "formulas.manage.saveFailed",
                            "Failed to update formula.",
                          ),
                        ),
                    },
                  );
                }}
                onRevert={(targetVersion) => {
                  revertFormula.mutate(
                    { key: formula.key, targetVersion },
                    {
                      onSuccess: () =>
                        toast.success(
                          t(
                            "formulas.manage.reverted",
                            "Formula reverted to v{{version}}.",
                            { version: targetVersion },
                          ),
                        ),
                      onError: () =>
                        toast.error(
                          t(
                            "formulas.manage.revertFailed",
                            "Failed to revert.",
                          ),
                        ),
                    },
                  );
                }}
                isSaving={updateFormula.isPending}
              />
            ))}
          </div>
        </div>
      ))}

      {Object.keys(grouped).length === 0 && (
        <p className="py-8 text-center text-sm text-frost">
          {t("formulas.manage.empty", "No formulas found.")}
        </p>
      )}
    </div>
  );
}

// --- Sub-components ---

interface FormulaCardProps {
  formula: FormulaResponse;
  isExpanded: boolean;
  isEditing: boolean;
  onToggleExpand: () => void;
  onToggleEdit: () => void;
  onSave: (req: FormulaUpdateRequest) => void;
  onRevert: (targetVersion: number) => void;
  isSaving: boolean;
}

function FormulaCard({
  formula,
  isExpanded,
  isEditing,
  onToggleExpand,
  onToggleEdit,
  onSave,
  onRevert,
  isSaving,
}: FormulaCardProps) {
  const { t } = useTranslation("modules");

  return (
    <Card>
      {/* Header row */}
      <button
        type="button"
        className="flex w-full items-center justify-between text-left"
        onClick={onToggleExpand}
      >
        <div className="flex items-center gap-3">
          <span className="font-data text-sm text-text-primary">
            {formula.name ?? formula.key}
          </span>
          {formula.category && (
            <Badge variant="info" size="sm">
              {formula.category}
            </Badge>
          )}
          <span className="font-data text-xs text-frost">v{formula.version}</span>
        </div>
        <span className="text-xs text-frost">
          {isExpanded ? "[-]" : "[+]"}
        </span>
      </button>

      {/* LaTeX preview (always visible) */}
      {formula.latex && (
        <div className="mt-2">
          <FormulaDisplay latex={formula.latex} />
        </div>
      )}

      {/* Expanded content */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.15 }}
            className="overflow-hidden"
          >
            <div className="mt-3 space-y-3 border-t border-graphite pt-3">
              {/* Expression */}
              <div>
                <span className="text-xs text-frost">
                  {t("formulas.manage.expression", "Expression")}
                </span>
                <p className="mt-1 rounded bg-void px-3 py-2 font-data text-xs text-text-primary">
                  {formula.expression}
                </p>
              </div>

              {/* Parameters */}
              {formula.parameters &&
                Object.keys(formula.parameters).length > 0 && (
                  <div>
                    <span className="text-xs text-frost">
                      {t("formulas.manage.parameters", "Parameters")}
                    </span>
                    <div className="mt-1 flex flex-wrap gap-2">
                      {Object.entries(formula.parameters).map(
                        ([name, spec]) => (
                          <span
                            key={name}
                            className="rounded bg-slate px-2 py-1 font-data text-xs text-text-secondary"
                          >
                            {name}={String((spec as { default?: number }).default ?? "?")}
                          </span>
                        ),
                      )}
                    </div>
                  </div>
                )}

              {/* Actions */}
              <div className="flex gap-2">
                <Button variant="secondary" size="sm" onClick={onToggleEdit}>
                  {isEditing
                    ? t("formulas.manage.cancelEdit", "Cancel")
                    : t("formulas.manage.edit", "Edit")}
                </Button>
              </div>

              {/* Edit form */}
              <AnimatePresence>
                {isEditing && (
                  <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.15 }}
                  >
                    <FormulaEditForm
                      formula={formula}
                      onSave={onSave}
                      onCancel={onToggleEdit}
                      isSaving={isSaving}
                    />
                  </motion.div>
                )}
              </AnimatePresence>

              {/* Version history */}
              <FormulaVersionsPanel
                formulaKey={formula.key}
                currentVersion={formula.version}
                onRevert={onRevert}
              />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </Card>
  );
}

// --- Edit form ---

interface FormulaEditFormProps {
  formula: FormulaResponse;
  onSave: (req: FormulaUpdateRequest) => void;
  onCancel: () => void;
  isSaving: boolean;
}

function FormulaEditForm({
  formula,
  onSave,
  onCancel,
  isSaving,
}: FormulaEditFormProps) {
  const { t } = useTranslation("modules");
  const [expression, setExpression] = useState(formula.expression);
  const [latex, setLatex] = useState(formula.latex ?? "");
  const [changeSummary, setChangeSummary] = useState("");

  return (
    <div className="space-y-3 rounded border border-graphite bg-slate p-4">
      <div>
        <label className="text-xs text-frost">
          {t("formulas.edit.expression", "Expression")}
        </label>
        <textarea
          value={expression}
          onChange={(e) => setExpression(e.target.value)}
          className="mt-1 w-full rounded border border-graphite bg-void px-3 py-2 font-data text-xs text-text-primary outline-none focus:border-stellar"
          rows={2}
        />
      </div>

      <div>
        <label className="text-xs text-frost">
          {t("formulas.edit.latex", "LaTeX")}
        </label>
        <textarea
          value={latex}
          onChange={(e) => setLatex(e.target.value)}
          className="mt-1 w-full rounded border border-graphite bg-void px-3 py-2 font-data text-xs text-text-primary outline-none focus:border-stellar"
          rows={2}
        />
        {latex && (
          <div className="mt-2 rounded bg-void p-2">
            <FormulaDisplay latex={latex} />
          </div>
        )}
      </div>

      <div>
        <label className="text-xs text-frost">
          {t("formulas.edit.changeSummary", "Change summary")}
        </label>
        <input
          type="text"
          value={changeSummary}
          onChange={(e) => setChangeSummary(e.target.value)}
          className="mt-1 w-full rounded border border-graphite bg-void px-3 py-2 text-xs text-text-primary outline-none focus:border-stellar"
          placeholder={t(
            "formulas.edit.changeSummaryPlaceholder",
            "What changed?",
          )}
        />
      </div>

      <div className="flex gap-2">
        <Button
          variant="primary"
          size="sm"
          isLoading={isSaving}
          onClick={() =>
            onSave({
              expression,
              latex: latex || undefined,
              change_summary: changeSummary,
            })
          }
        >
          {t("formulas.edit.save", "Save")}
        </Button>
        <Button variant="ghost" size="sm" onClick={onCancel}>
          {t("formulas.edit.cancel", "Cancel")}
        </Button>
      </div>
    </div>
  );
}

// --- Version history ---

interface FormulaVersionsPanelProps {
  formulaKey: string;
  currentVersion: number;
  onRevert: (targetVersion: number) => void;
}

function FormulaVersionsPanel({
  formulaKey,
  currentVersion,
  onRevert,
}: FormulaVersionsPanelProps) {
  const { t } = useTranslation("modules");
  const [showVersions, setShowVersions] = useState(false);
  const { data: versionsData, isLoading } = useFormulaVersions(
    formulaKey,
    showVersions,
  );

  return (
    <div>
      <button
        type="button"
        className="text-xs text-signal hover:underline"
        onClick={() => setShowVersions(!showVersions)}
      >
        {showVersions
          ? t("formulas.versions.hide", "Hide version history")
          : t("formulas.versions.show", "Show version history")}
      </button>

      <AnimatePresence>
        {showVersions && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.15 }}
            className="mt-2 overflow-hidden"
          >
            {isLoading ? (
              <div className="flex justify-center py-4">
                <LoadingSpinner size="sm" />
              </div>
            ) : (
              <div className="space-y-1">
                {versionsData?.versions.map((v: FormulaVersionResponse) => (
                  <div
                    key={v.id}
                    className="flex items-center justify-between rounded bg-void px-3 py-2"
                  >
                    <div className="flex items-center gap-3">
                      <span className="font-data text-xs font-semibold text-text-primary">
                        v{v.version}
                      </span>
                      <span className="text-xs text-frost">
                        {v.change_summary || "--"}
                      </span>
                      <span className="text-xs text-text-tertiary">
                        {new Date(v.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    {v.version !== currentVersion && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => onRevert(v.version)}
                      >
                        {t("formulas.versions.revert", "Revert")}
                      </Button>
                    )}
                  </div>
                ))}
                {(!versionsData?.versions ||
                  versionsData.versions.length === 0) && (
                  <p className="py-2 text-center text-xs text-frost">
                    {t("formulas.versions.empty", "No version history.")}
                  </p>
                )}
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// --- Helpers ---

function groupByModule(formulas: FormulaResponse[]): Record<string, FormulaResponse[]> {
  return formulas.reduce<Record<string, FormulaResponse[]>>((acc, f) => {
    const mod = f.module ?? "other";
    if (!acc[mod]) acc[mod] = [];
    acc[mod].push(f);
    return acc;
  }, {});
}
