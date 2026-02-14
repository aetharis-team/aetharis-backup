export type ModuleTier = "free" | "premium";

export interface ModuleDefinition {
  name: string;
  displayName: string;
  description: string;
  version: string;
  tier: ModuleTier;
  icon: string;
  path: string;
}
