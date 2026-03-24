export const systemStatusKeys = {
  all: ["system-status"] as const,
  summary: () => [...systemStatusKeys.all, "summary"] as const,
};
