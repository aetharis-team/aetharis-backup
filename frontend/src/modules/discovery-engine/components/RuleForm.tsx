import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import type { RuleCreate, RuleCondition, RulePriority } from "@/api/types";

/** RuleCondition extended with a frontend-only key for React list rendering. */
type FormCondition = RuleCondition & { _id: string };

interface RuleFormProps {
  onSubmit: (rule: RuleCreate) => void;
  isLoading?: boolean;
  initialValues?: RuleCreate;
}

function generateId(): string {
  if (typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  // Fallback for HTTP (non-secure) contexts where crypto.randomUUID is unavailable
  return Array.from(crypto.getRandomValues(new Uint8Array(16)))
    .map((b, i) => {
      const hex = b.toString(16).padStart(2, "0");
      return i === 4 || i === 6 || i === 8 || i === 10 ? `-${hex}` : hex;
    })
    .join("");
}

const EMPTY_CONDITION = (): FormCondition => ({ _id: generateId(), field: "", operator: ">", value: undefined });

export default function RuleForm({ onSubmit, isLoading, initialValues }: RuleFormProps) {
  const { t } = useTranslation("modules");
  const isEdit = !!initialValues;
  const [name, setName] = useState(initialValues?.name ?? "");
  const [description, setDescription] = useState(initialValues?.description ?? "");
  const [priority, setPriority] = useState<RulePriority>(initialValues?.priority ?? "medium");
  const [conditions, setConditions] = useState<FormCondition[]>(
    initialValues?.conditions.map((c) => ({ ...c, _id: generateId() })) ?? [EMPTY_CONDITION()],
  );
  const [tagInput, setTagInput] = useState("");
  const [tags, setTags] = useState<string[]>(initialValues?.tags ?? []);

  const handleAddCondition = useCallback(() => {
    setConditions((prev) => [...prev, EMPTY_CONDITION()]);
  }, []);

  const handleRemoveCondition = useCallback((index: number) => {
    setConditions((prev) => prev.filter((_, i) => i !== index));
  }, []);

  const handleConditionChange = useCallback(
    (index: number, field: keyof RuleCondition, raw: string) => {
      setConditions((prev) =>
        prev.map((c, i) => {
          if (i !== index) return c;
          if (field === "value") {
            const num = parseFloat(raw);
            return { ...c, value: isNaN(num) ? undefined : num };
          }
          return { ...c, [field]: raw };
        }),
      );
    },
    [],
  );

  const handleSubmit = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      if (!name.trim() || conditions.length === 0) return;
      onSubmit({
        name: name.trim(),
        description: description.trim() || undefined,
        conditions: conditions.filter((c) => c.field.trim()).map(({ _id, ...rest }) => rest),
        priority,
        tags,
      });
    },
    [name, description, priority, conditions, tags, onSubmit],
  );

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label htmlFor="rule-name" className="mb-1 block text-xs text-text-secondary">{t("discoveryEngine.rules.name")}</label>
          <input
            id="rule-name"
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full rounded border border-graphite bg-slate px-3 py-1.5 text-sm text-text-primary"
          />
        </div>
        <div>
          <label htmlFor="rule-priority" className="mb-1 block text-xs text-text-secondary">{t("discoveryEngine.rules.priority")}</label>
          <select
            id="rule-priority"
            value={priority}
            onChange={(e) => setPriority(e.target.value as RulePriority)}
            className="w-full rounded border border-graphite bg-slate px-3 py-1.5 text-sm text-text-primary"
          >
            <option value="low">{t("discoveryEngine.rules.low")}</option>
            <option value="medium">{t("discoveryEngine.rules.medium")}</option>
            <option value="high">{t("discoveryEngine.rules.high")}</option>
            <option value="critical">{t("discoveryEngine.rules.critical")}</option>
          </select>
        </div>
      </div>
      <div>
        <label htmlFor="rule-description" className="mb-1 block text-xs text-text-secondary">{t("discoveryEngine.rules.description")}</label>
        <input
          id="rule-description"
          type="text"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="w-full rounded border border-graphite bg-slate px-3 py-1.5 text-sm text-text-primary"
        />
      </div>

      <div className="space-y-2">
        <p className="text-xs text-text-secondary">{t("discoveryEngine.rules.conditions")}</p>
        {conditions.map((cond, i) => (
          <div key={cond._id} className="flex items-center gap-2">
            <input
              type="text"
              value={cond.field}
              onChange={(e) => handleConditionChange(i, "field", e.target.value)}
              placeholder={t("discoveryEngine.rules.field")}
              className="w-32 rounded border border-graphite bg-slate px-2 py-1 font-data text-sm text-text-primary placeholder:text-text-tertiary"
            />
            <select
              value={cond.operator}
              onChange={(e) => handleConditionChange(i, "operator", e.target.value)}
              className="rounded border border-graphite bg-slate px-2 py-1 text-sm text-text-primary"
            >
              {[">", "<", ">=", "<=", "==", "!=", "between", "is_null", "not_null"].map((op) => (
                <option key={op} value={op}>{op}</option>
              ))}
            </select>
            <input
              type="text"
              value={cond.value != null ? String(cond.value) : ""}
              onChange={(e) => handleConditionChange(i, "value", e.target.value)}
              placeholder={t("discoveryEngine.rules.value")}
              className="w-24 rounded border border-graphite bg-slate px-2 py-1 font-data text-sm text-text-primary placeholder:text-text-tertiary"
            />
            {conditions.length > 1 && (
              <button
                type="button"
                onClick={() => handleRemoveCondition(i)}
                className="text-xs text-flare hover:text-flare/80"
              >
                {t("discoveryEngine.rules.remove")}
              </button>
            )}
          </div>
        ))}
        <button
          type="button"
          onClick={handleAddCondition}
          className="text-xs text-signal hover:text-signal/80"
        >
          {t("discoveryEngine.rules.addCondition")}
        </button>
      </div>

      {/* Tags */}
      <div>
        <label htmlFor="rule-tags" className="mb-1 block text-xs text-text-secondary">{t("discoveryEngine.rules.tags")}</label>
        <div className="flex flex-wrap items-center gap-1">
          {tags.map((tag) => (
            <span key={tag} className="flex items-center gap-1 rounded bg-slate px-2 py-0.5 text-xs text-text-secondary">
              {tag}
              <button
                type="button"
                onClick={() => setTags((prev) => prev.filter((t) => t !== tag))}
                className="text-flare hover:text-flare/80"
                aria-label={`${t("discoveryEngine.rules.removeTag")} ${tag}`}
              >
                x
              </button>
            </span>
          ))}
          <input
            id="rule-tags"
            type="text"
            value={tagInput}
            onChange={(e) => setTagInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === ",") {
                e.preventDefault();
                const val = tagInput.trim().toLowerCase();
                if (val && !tags.includes(val)) {
                  setTags((prev) => [...prev, val]);
                }
                setTagInput("");
              }
            }}
            placeholder={t("discoveryEngine.rules.tagPlaceholder")}
            className="w-32 rounded border border-graphite bg-slate px-2 py-1 text-xs text-text-primary placeholder:text-text-tertiary"
          />
        </div>
      </div>

      <Button size="md" isLoading={isLoading} disabled={!name.trim()}>
        {isEdit ? t("discoveryEngine.rules.saveRule") : t("discoveryEngine.rules.createRule")}
      </Button>
    </form>
  );
}
