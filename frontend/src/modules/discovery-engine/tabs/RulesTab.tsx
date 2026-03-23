import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Button, CenteredSpinner, Modal } from "@/shared/components";
import { useRules, useCreateRule, useUpdateRule, useToggleRule, useDeleteRule } from "../hooks";
import { useAuthStore } from "@/store/auth";
import type { RuleCreate, RuleResponse } from "@/api/types";
import RuleCard from "../components/RuleCard";
import RuleForm from "../components/RuleForm";

export default function RulesTab() {
  const { t } = useTranslation("modules");
  const isAdmin = useAuthStore((s) => s.isAdmin);
  const { data: rules, isLoading, isError } = useRules();
  const createRule = useCreateRule();
  const updateRule = useUpdateRule();
  const toggleRule = useToggleRule();
  const deleteRule = useDeleteRule();
  const [showForm, setShowForm] = useState(false);
  const [editingRule, setEditingRule] = useState<RuleResponse | null>(null);

  const presets = (rules ?? []).filter((r: RuleResponse) => r.is_preset);
  const custom = (rules ?? []).filter((r: RuleResponse) => !r.is_preset);

  const handleToggle = useCallback(
    (ruleId: string) => toggleRule.mutate(ruleId),
    [toggleRule],
  );

  const handleDelete = useCallback(
    (ruleId: string) => deleteRule.mutate(ruleId),
    [deleteRule],
  );

  const handleCreate = useCallback(
    (body: RuleCreate) => {
      createRule.mutate(body, {
        onSuccess: () => setShowForm(false),
      });
    },
    [createRule],
  );

  const handleEdit = useCallback((rule: RuleResponse) => {
    setEditingRule(rule);
  }, []);

  const handleUpdate = useCallback(
    (body: RuleCreate) => {
      if (!editingRule) return;
      updateRule.mutate(
        { ruleId: editingRule.id, body },
        { onSuccess: () => setEditingRule(null) },
      );
    },
    [editingRule, updateRule],
  );

  useEffect(() => {
    if (isError) {
      toast.error(t("discoveryEngine.rules.loadError"));
    }
  }, [isError, t]);

  if (isLoading) {
    return <CenteredSpinner />;
  }

  if (isError) {
    return (
      <div className="rounded-lg border border-alert/30 bg-alert/5 p-4 text-sm text-alert">
        {t("discoveryEngine.rules.loadError")}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium text-text-secondary">{t("discoveryEngine.rules.title")}</h3>
        <Button size="sm" onClick={() => setShowForm(true)}>{t("discoveryEngine.rules.newRule")}</Button>
      </div>

      {/* Presets */}
      <div className="space-y-3">
        <h4 className="text-xs font-medium uppercase tracking-wider text-text-secondary">{t("discoveryEngine.rules.presets")}</h4>
        {presets.length === 0 && (
          <p className="text-xs text-text-secondary">{t("discoveryEngine.rules.noPresets")}</p>
        )}
        {presets.map((rule: RuleResponse) => (
          <RuleCard key={rule.id} rule={rule} onToggle={handleToggle} onDelete={handleDelete} canTogglePreset={isAdmin} />
        ))}
      </div>

      {/* Custom */}
      <div className="space-y-3">
        <h4 className="text-xs font-medium uppercase tracking-wider text-text-secondary">{t("discoveryEngine.rules.custom")}</h4>
        {custom.length === 0 && (
          <p className="text-xs text-text-secondary">{t("discoveryEngine.rules.noCustom")}</p>
        )}
        {custom.map((rule: RuleResponse) => (
          <RuleCard key={rule.id} rule={rule} onToggle={handleToggle} onDelete={handleDelete} onEdit={handleEdit} />
        ))}
      </div>

      {/* Create modal */}
      <Modal open={showForm} onClose={() => setShowForm(false)}>
        <h2 className="mb-4 text-lg font-medium text-text-primary">{t("discoveryEngine.rules.newRuleTitle")}</h2>
        <RuleForm onSubmit={handleCreate} isLoading={createRule.isPending} />
      </Modal>

      {/* Edit modal */}
      <Modal open={!!editingRule} onClose={() => setEditingRule(null)}>
        <h2 className="mb-4 text-lg font-medium text-text-primary">{t("discoveryEngine.rules.editRuleTitle")}</h2>
        {editingRule && (
          <RuleForm
            onSubmit={handleUpdate}
            isLoading={updateRule.isPending}
            initialValues={{
              name: editingRule.name,
              description: editingRule.description,
              conditions: editingRule.conditions.map((c) => ({
                field: String(c.field ?? ""),
                operator: String(c.operator ?? ">"),
                value: c.value as number | undefined,
              })),
              priority: editingRule.priority as "low" | "medium" | "high" | "critical",
              tags: editingRule.tags,
            }}
          />
        )}
      </Modal>
    </div>
  );
}
