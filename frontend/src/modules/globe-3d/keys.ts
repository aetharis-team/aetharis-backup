export const globe3dKeys = {
  all: ["globe-3d"] as const,
  views: () => [...globe3dKeys.all, "views"] as const,
  view: (viewId: string) => [...globe3dKeys.all, "view", viewId] as const,
  tracked: () => [...globe3dKeys.all, "tracked"] as const,
  orbitalInfo: (noradId: number) =>
    [...globe3dKeys.all, "orbital-info", noradId] as const,
  groundTrack: (noradId: number, durationMinutes: number, stepSeconds: number) =>
    [...globe3dKeys.all, "ground-track", noradId, durationMinutes, stepSeconds] as const,
};
