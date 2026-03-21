import type { QueryParams, CrossmatchParams } from "./types";

export const cosmicQueryKeys = {
  all: ["cosmic-queries"] as const,
  catalogs: () => [...cosmicQueryKeys.all, "catalogs"] as const,
  query: (p: QueryParams) => [...cosmicQueryKeys.all, "query", p] as const,
  crossmatch: (p: CrossmatchParams) => [...cosmicQueryKeys.all, "crossmatch", p] as const,
  resolve: (name: string) => [...cosmicQueryKeys.all, "resolve", name] as const,
  llmStatus: () => [...cosmicQueryKeys.all, "llm-status"] as const,
  history: () => [...cosmicQueryKeys.all, "history"] as const,
  savedQueries: () => [...cosmicQueryKeys.all, "saved-queries"] as const,
};
