import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  fetchAllFormulas,
  fetchFormulaVersions,
  updateFormula,
  revertFormula,
} from "@/api/formulas";
import { formulaKeys } from "./useFormulas";

export const adminFormulaKeys = {
  all: () => [...formulaKeys.all, "admin"] as const,
  versions: (key: string) => [...adminFormulaKeys.all(), "versions", key] as const,
};

export function useAllFormulas() {
  return useQuery({
    queryKey: adminFormulaKeys.all(),
    queryFn: fetchAllFormulas,
  });
}

export function useFormulaVersions(key: string, enabled = true) {
  return useQuery({
    queryKey: adminFormulaKeys.versions(key),
    queryFn: () => fetchFormulaVersions(key),
    enabled,
  });
}

export function useUpdateFormula() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ key, body }: { key: string; body: Record<string, unknown> }) =>
      updateFormula(key, body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: formulaKeys.all });
    },
  });
}

export function useRevertFormula() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ key, targetVersion }: { key: string; targetVersion: number }) =>
      revertFormula(key, targetVersion),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: formulaKeys.all });
    },
  });
}
