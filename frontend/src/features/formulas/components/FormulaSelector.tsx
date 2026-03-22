import { Card } from "@/shared/components";
import type { FormulaResponse } from "@/api/types";

interface FormulaSelectorProps {
  formulas: FormulaResponse[];
  value: string;
  onChange: (value: string) => void;
  label: string;
  placeholder?: string;
  showVersion?: boolean;
}

export default function FormulaSelector({
  formulas,
  value,
  onChange,
  label,
  placeholder = "",
  showVersion = false,
}: FormulaSelectorProps) {
  return (
    <Card>
      <label className="text-xs font-semibold uppercase tracking-wider text-frost">
        {label}
      </label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="mt-2 w-full rounded border border-graphite bg-void px-3 py-2 text-sm text-text-primary outline-none focus:border-stellar"
      >
        {placeholder && <option value="">{placeholder}</option>}
        {formulas.map((f) => (
          <option key={f.key} value={f.key}>
            {f.name ?? f.key}
            {showVersion ? ` (v${f.version})` : ""}
          </option>
        ))}
      </select>
    </Card>
  );
}
