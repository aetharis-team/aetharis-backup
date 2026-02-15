import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  fetchModuleFormulas,
  fetchUserOverrides,
  updateUserOverride,
  deleteUserOverride,
} from "@/api/formulas";

export const formulaKeys = {
  all: ["formulas"] as const,
  module: (m: string) => [...formulaKeys.all, "module", m] as const,
  overrides: () => [...formulaKeys.all, "overrides"] as const,
};

export function useModuleFormulas(module: string) {
  return useQuery({
    queryKey: formulaKeys.module(module),
    queryFn: () => fetchModuleFormulas(module),
  });
}

export function useUserOverrides() {
  return useQuery({
    queryKey: formulaKeys.overrides(),
    queryFn: fetchUserOverrides,
  });
}

export function useUpdateOverride() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ key, parameters }: { key: string; parameters: Record<string, unknown> }) =>
      updateUserOverride(key, parameters),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: formulaKeys.overrides() });
    },
  });
}

export function useDeleteOverride() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (key: string) => deleteUserOverride(key),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: formulaKeys.overrides() });
    },
  });
}
