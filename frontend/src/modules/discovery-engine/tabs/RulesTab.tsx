import { useCallback, useState } from "react";
import { Button, LoadingSpinner, Modal } from "@/shared/components";
import { useRules, useCreateRule, useToggleRule, useDeleteRule } from "../api";
import type { RuleCreate, RuleResponse } from "../types";
import RuleCard from "../components/RuleCard";
import RuleForm from "../components/RuleForm";

export default function RulesTab() {
  const { data: rules, isLoading } = useRules();
  const createRule = useCreateRule();
  const toggleRule = useToggleRule();
  const deleteRule = useDeleteRule();
  const [showForm, setShowForm] = useState(false);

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

  if (isLoading) {
    return (
      <div className="flex justify-center py-8">
        <LoadingSpinner size="md" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium text-text-secondary">Discovery Rules</h3>
        <Button size="sm" onClick={() => setShowForm(true)}>New rule</Button>
      </div>

      {/* Presets */}
      <div className="space-y-3">
        <h4 className="text-xs font-medium uppercase tracking-wider text-text-tertiary">Presets</h4>
        {presets.length === 0 && (
          <p className="text-xs text-text-tertiary">No preset rules.</p>
        )}
        {presets.map((rule: RuleResponse) => (
          <RuleCard key={rule.id} rule={rule} onToggle={handleToggle} onDelete={handleDelete} />
        ))}
      </div>

      {/* Custom */}
      <div className="space-y-3">
        <h4 className="text-xs font-medium uppercase tracking-wider text-text-tertiary">Custom</h4>
        {custom.length === 0 && (
          <p className="text-xs text-text-tertiary">No custom rules yet.</p>
        )}
        {custom.map((rule: RuleResponse) => (
          <RuleCard key={rule.id} rule={rule} onToggle={handleToggle} onDelete={handleDelete} />
        ))}
      </div>

      {/* Create modal */}
      <Modal open={showForm} onClose={() => setShowForm(false)}>
        <h2 className="mb-4 text-lg font-medium text-text-primary">New Discovery Rule</h2>
        <RuleForm onSubmit={handleCreate} isLoading={createRule.isPending} />
      </Modal>
    </div>
  );
}
