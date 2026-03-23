import { useState } from "react";
import { useTranslation } from "react-i18next";

interface TagsInputProps {
  value: string[];
  onChange: (tags: string[]) => void;
}

export default function TagsInput({ value, onChange }: TagsInputProps) {
  const { t } = useTranslation("modules");
  const [tagInput, setTagInput] = useState("");

  return (
    <div>
      <label htmlFor="rule-tags" className="mb-1 block text-xs text-text-secondary">
        {t("discoveryEngine.rules.tags")}
      </label>
      <div className="flex flex-wrap items-center gap-1">
        {value.map((tag) => (
          <span key={tag} className="flex items-center gap-1 rounded bg-slate px-2 py-0.5 text-xs text-text-secondary">
            {tag}
            <button
              type="button"
              onClick={() => onChange(value.filter((v) => v !== tag))}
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
              if (val && !value.includes(val)) {
                onChange([...value, val]);
              }
              setTagInput("");
            }
          }}
          placeholder={t("discoveryEngine.rules.tagPlaceholder")}
          className="w-32 rounded border border-graphite bg-slate px-2 py-1 text-xs text-text-primary placeholder:text-text-tertiary"
        />
      </div>
    </div>
  );
}
