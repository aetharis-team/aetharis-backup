import { create } from "zustand";
import type { ModuleDefinition, ModuleTier } from "@/shared/types/modules";

const MODULE_DEFINITIONS: ModuleDefinition[] = [
  {
    name: "cosmic_queries",
    displayName: "Cosmic Queries",
    description: "Natural language queries for space data",
    version: "1.0.0",
    tier: "free" as ModuleTier,
    icon: "Telescope",
    path: "/modules/cosmic-queries",
  },
  {
    name: "discovery_engine",
    displayName: "Discovery Engine",
    description: "AI-powered discovery of celestial patterns",
    version: "1.0.0",
    tier: "free" as ModuleTier,
    icon: "Sparkles",
    path: "/modules/discovery-engine",
  },
  {
    name: "launch_risk",
    displayName: "Launch Risk",
    description: "Launch window risk assessment",
    version: "1.0.0",
    tier: "premium" as ModuleTier,
    icon: "Rocket",
    path: "/modules/launch-risk",
  },
  {
    name: "globe_3d",
    displayName: "Globe 3D",
    description: "Interactive 3D globe visualization",
    version: "1.0.0",
    tier: "premium" as ModuleTier,
    icon: "Globe",
    path: "/modules/globe-3d",
  },
];

const DEFAULT_ENABLED = ["cosmic_queries", "discovery_engine"];

interface ModuleState {
  definitions: ModuleDefinition[];
  enabledModules: string[];
  userRole: string;
}

interface ModuleActions {
  toggleModule: (name: string) => void;
  setEnabledModules: (modules: string[]) => void;
  syncFromUser: (role: string) => void;
  isModuleLocked: (name: string) => boolean;
  getActiveModules: () => ModuleDefinition[];
  reset: () => void;
}

export const useModuleStore = create<ModuleState & ModuleActions>()((set, get) => ({
  definitions: MODULE_DEFINITIONS,
  enabledModules: [...DEFAULT_ENABLED],
  userRole: "user",

  toggleModule: (name) => {
    const { definitions, enabledModules, userRole } = get();
    const mod = definitions.find((d) => d.name === name);
    if (!mod) return;

    // Block premium modules for non-premium users
    if (mod.tier === "premium" && userRole === "user") return;

    if (enabledModules.includes(name)) {
      set({ enabledModules: enabledModules.filter((m) => m !== name) });
    } else {
      set({ enabledModules: [...enabledModules, name] });
    }
  },

  setEnabledModules: (modules) => {
    set({ enabledModules: modules });
  },

  syncFromUser: (role) => {
    const { definitions, enabledModules } = get();
    if (role !== "user") {
      const premiumNames = definitions
        .filter((d) => d.tier === "premium")
        .map((d) => d.name);
      const missing = premiumNames.filter((n) => !enabledModules.includes(n));
      if (missing.length > 0) {
        set({ userRole: role, enabledModules: [...enabledModules, ...missing] });
        return;
      }
    }
    set({ userRole: role });
  },

  isModuleLocked: (name) => {
    const { definitions, userRole } = get();
    const mod = definitions.find((d) => d.name === name);
    if (!mod) return false;
    return mod.tier === "premium" && userRole === "user";
  },

  getActiveModules: () => {
    const { definitions, enabledModules, userRole } = get();
    return definitions.filter(
      (d) =>
        enabledModules.includes(d.name) &&
        !(d.tier === "premium" && userRole === "user"),
    );
  },

  reset: () => {
    set({
      enabledModules: [...DEFAULT_ENABLED],
      userRole: "user",
    });
  },
}));
