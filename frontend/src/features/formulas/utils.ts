import type { FormulaResponse } from "@/api/types";

/**
 * Groups a flat list of formulas by their `module` field.
 */
export function groupByModule(formulas: FormulaResponse[]): Record<string, FormulaResponse[]> {
  return formulas.reduce<Record<string, FormulaResponse[]>>((acc, f) => {
    const mod = f.module ?? "other";
    if (!acc[mod]) acc[mod] = [];
    acc[mod].push(f);
    return acc;
  }, {});
}
