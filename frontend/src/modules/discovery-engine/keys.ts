export const discoveryKeys = {
  all: ["discovery-engine"] as const,
  rules: () => [...discoveryKeys.all, "rules"] as const,
  pois: (filters?: object) => [...discoveryKeys.all, "pois", filters] as const,
  poi: (id: string) => [...discoveryKeys.all, "poi", id] as const,
  stats: () => [...discoveryKeys.all, "stats"] as const,
};
