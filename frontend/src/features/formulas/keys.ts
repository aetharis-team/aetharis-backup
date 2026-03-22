export const formulaKeys = {
  all: ["formulas"] as const,
  detail: (key: string) => [...formulaKeys.all, "detail", key] as const,
  module: (m: string) => [...formulaKeys.all, "module", m] as const,
  overrides: () => [...formulaKeys.all, "overrides"] as const,
  override: (key: string) => [...formulaKeys.all, "override", key] as const,
  admin: () => [...formulaKeys.all, "admin"] as const,
  versions: (key: string) => [...formulaKeys.all, "admin", "versions", key] as const,
};
