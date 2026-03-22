import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Badge, Button, Card } from "@/shared/components";
import type { RuleResponse } from "@/api/types";

interface RuleCardProps {
  rule: RuleResponse;
  onToggle: (ruleId: string) => void;
  onDelete: (ruleId: string) => void;
  onEdit?: (rule: RuleResponse) => void;
  canTogglePreset?: boolean;
}

const priorityVariant: Record<string, "danger" | "warning" | "info" | "success"> = {
  critical: "danger",
  high: "warning",
  medium: "info",
  low: "success",
};

const priorityColor: Record<string, string> = {
  critical: "#f85149",
  high: "#d29922",
  medium: "#58a6ff",
  low: "#8b949e",
};

export default function RuleCard({ rule, onToggle, onDelete, onEdit, canTogglePreset = false }: RuleCardProps) {
  const { t } = useTranslation("modules");
  const [expanded, setExpanded] = useState(false);
  const toggleDisabled = rule.is_preset && !canTogglePreset;
  const handleToggle = useCallback(() => {
    if (!toggleDisabled) onToggle(rule.id);
  }, [rule.id, onToggle, toggleDisabled]);
  const handleDelete = useCallback(() => onDelete(rule.id), [rule.id, onDelete]);
  const handleEdit = useCallback(() => onEdit?.(rule), [rule, onEdit]);

  return (
    <Card spectralColor={priorityColor[rule.priority] ?? "#58a6ff"}>
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex items-center gap-2">
            <span className="text-sm font-medium text-text-primary">{rule.name}</span>
            <Badge variant={priorityVariant[rule.priority] ?? "info"} size="sm">
              {t(`discoveryEngine.rules.${rule.priority}`)}
            </Badge>
            {rule.is_preset && (
              <Badge variant="success" size="sm">{t("discoveryEngine.rules.preset")}</Badge>
            )}
          </div>
          {rule.description && (
            <p className="text-xs text-text-secondary">{rule.description}</p>
          )}
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="text-xs text-signal hover:text-signal/80"
          >
            {expanded
              ? t("discoveryEngine.rules.collapse")
              : t("discoveryEngine.rules.expand", { count: rule.conditions.length })}
          </button>
          {expanded && (
            <>
              <div className="space-y-1">
                {rule.conditions.map((cond) => (
                  <p key={`${String(cond.field)}:${String(cond.operator)}:${String(cond.value ?? "")}`} className="font-data text-xs text-text-secondary">
                    {String(cond.field)} {String(cond.operator)} {cond.value != null ? String(cond.value) : ""}
                  </p>
                ))}
              </div>
              {rule.tags.length > 0 && (
                <div className="flex gap-1">
                  {rule.tags.map((tag) => (
                    <span key={tag} className="rounded bg-slate px-2 py-0.5 text-xs text-text-secondary">
                      {tag}
                    </span>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
        <div className="flex flex-shrink-0 items-center gap-2">
          <label className={`flex items-center ${toggleDisabled ? "cursor-not-allowed opacity-50" : "cursor-pointer"}`}>
            <input
              type="checkbox"
              checked={rule.enabled}
              onChange={handleToggle}
              disabled={toggleDisabled}
              className="accent-stellar"
              aria-label="Enable rule"
            />
          </label>
          {!rule.is_preset && onEdit && (
            <Button variant="secondary" size="sm" onClick={handleEdit}>
              {t("discoveryEngine.rules.edit")}
            </Button>
          )}
          {!rule.is_preset && (
            <Button variant="danger" size="sm" onClick={handleDelete}>
              {t("discoveryEngine.rules.remove")}
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}
