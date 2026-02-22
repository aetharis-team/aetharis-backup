import { describe, it, expect, beforeEach } from "vitest";
import { useModuleStore } from "./modules";

describe("Module Store", () => {
  beforeEach(() => {
    useModuleStore.getState().reset();
  });

  it("has 4 module definitions", () => {
    expect(useModuleStore.getState().definitions).toHaveLength(4);
  });

  it("contains cosmic_queries, discovery_engine, launch_risk, globe_3d", () => {
    const names = useModuleStore.getState().definitions.map((d) => d.name);
    expect(names).toContain("cosmic_queries");
    expect(names).toContain("discovery_engine");
    expect(names).toContain("launch_risk");
    expect(names).toContain("globe_3d");
  });

  it("defaults to cosmic_queries and discovery_engine enabled", () => {
    const enabled = useModuleStore.getState().enabledModules;
    expect(enabled).toContain("cosmic_queries");
    expect(enabled).toContain("discovery_engine");
    expect(enabled).toHaveLength(2);
  });

  it("toggleModule enables a disabled module", () => {
    // First disable a free module, then re-enable it
    useModuleStore.getState().toggleModule("cosmic_queries");
    expect(useModuleStore.getState().enabledModules).not.toContain("cosmic_queries");
    useModuleStore.getState().toggleModule("cosmic_queries");
    expect(useModuleStore.getState().enabledModules).toContain("cosmic_queries");
  });

  it("toggleModule disables an enabled module", () => {
    useModuleStore.getState().toggleModule("cosmic_queries");
    expect(useModuleStore.getState().enabledModules).not.toContain("cosmic_queries");
  });

  it("toggleModule blocks premium modules when role=user", () => {
    useModuleStore.getState().syncFromUser("user");
    useModuleStore.getState().toggleModule("launch_risk");
    // launch_risk is premium, should not be enabled for user role
    expect(useModuleStore.getState().enabledModules).not.toContain("launch_risk");
  });

  it("toggleModule allows premium modules when role=premium", () => {
    useModuleStore.getState().syncFromUser("premium");
    // syncFromUser auto-enables premium modules; toggle once to disable, once to re-enable
    useModuleStore.getState().toggleModule("launch_risk");
    useModuleStore.getState().toggleModule("launch_risk");
    expect(useModuleStore.getState().enabledModules).toContain("launch_risk");
  });

  it("toggleModule allows premium modules when role=admin", () => {
    useModuleStore.getState().syncFromUser("admin");
    // syncFromUser auto-enables premium modules; toggle once to disable, once to re-enable
    useModuleStore.getState().toggleModule("launch_risk");
    useModuleStore.getState().toggleModule("launch_risk");
    expect(useModuleStore.getState().enabledModules).toContain("launch_risk");
  });

  it("isModuleLocked returns true for premium when role=user", () => {
    useModuleStore.getState().syncFromUser("user");
    expect(useModuleStore.getState().isModuleLocked("launch_risk")).toBe(true);
    expect(useModuleStore.getState().isModuleLocked("globe_3d")).toBe(true);
  });

  it("isModuleLocked returns false for free modules", () => {
    useModuleStore.getState().syncFromUser("user");
    expect(useModuleStore.getState().isModuleLocked("cosmic_queries")).toBe(false);
  });

  it("isModuleLocked returns false for premium when role=premium", () => {
    useModuleStore.getState().syncFromUser("premium");
    expect(useModuleStore.getState().isModuleLocked("launch_risk")).toBe(false);
  });

  it("getActiveModules returns enabled and unlocked modules", () => {
    useModuleStore.getState().syncFromUser("user");
    const active = useModuleStore.getState().getActiveModules();
    expect(active.map((m) => m.name)).toEqual(["cosmic_queries", "discovery_engine"]);
  });

  it("setEnabledModules replaces the list", () => {
    useModuleStore.getState().setEnabledModules(["globe_3d"]);
    expect(useModuleStore.getState().enabledModules).toEqual(["globe_3d"]);
  });
});
