// -- Query key factory -------------------------------------------------------

export const launchRiskKeys = {
  all: ["launch-risk"] as const,
  sites: () => [...launchRiskKeys.all, "sites"] as const,
  site: (name: string) => [...launchRiskKeys.all, "site", name] as const,
  orbits: () => [...launchRiskKeys.all, "orbits"] as const,
  orbit: (name: string) => [...launchRiskKeys.all, "orbit", name] as const,
  dataSources: () => [...launchRiskKeys.all, "data-sources"] as const,
  history: () => [...launchRiskKeys.all, "history"] as const,
  assessment: (id: string) => [...launchRiskKeys.all, "assessment", id] as const,
  orbitalData: (orbitName?: string, altMin?: number, altMax?: number, limit?: number) =>
    [...launchRiskKeys.all, "orbital-data", orbitName, altMin, altMax, limit] as const,
  spaceTrackObjects: (limit?: number) =>
    [...launchRiskKeys.all, "spacetrack-objects", limit] as const,
  spaceTrackStatus: () => [...launchRiskKeys.all, "spacetrack-status"] as const,
  tleCategories: () => [...launchRiskKeys.all, "tle-categories"] as const,
  tleData: (category: string, limit?: number) =>
    [...launchRiskKeys.all, "tle-data", category, limit] as const,
};
