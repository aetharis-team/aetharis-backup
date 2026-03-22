import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  fetchAllFormulas,
  fetchFormula,
  fetchFormulaVersions,
  fetchModuleFormulas,
  fetchUserOverride,
  fetchUserOverrides,
  updateUserOverride,
  deleteUserOverride,
  updateFormula,
  revertFormula,
  previewFormula,
} from "./api";
import type { FormulaPreviewRequest, FormulaUpdateRequest } from "@/api/types";

export const formulaKeys = {
  all: ["formulas"] as const,
  detail: (key: string) => [...formulaKeys.all, "detail", key] as const,
  module: (m: string) => [...formulaKeys.all, "module", m] as const,
  overrides: () => [...formulaKeys.all, "overrides"] as const,
  override: (key: string) => [...formulaKeys.all, "override", key] as const,
  admin: () => [...formulaKeys.all, "admin"] as const,
  versions: (key: string) => [...formulaKeys.all, "admin", "versions", key] as const,
};

// --- User hooks ---

export function useModuleFormulas(module: string) {
  return useQuery({
    queryKey: formulaKeys.module(module),
    queryFn: () => fetchModuleFormulas(module),
    select: (data) => data.formulas,
  });
}

export function useUserOverride(key: string) {
  return useQuery({
    queryKey: formulaKeys.override(key),
    queryFn: () => fetchUserOverride(key),
    enabled: key !== "",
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
    mutationFn: ({
      key,
      parameters,
    }: {
      key: string;
      parameters: Record<string, unknown>;
    }) => updateUserOverride(key, parameters),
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

// --- Detail hook ---

export function useFormula(key: string) {
  return useQuery({
    queryKey: formulaKeys.detail(key),
    queryFn: () => fetchFormula(key),
    enabled: key !== "",
  });
}

// --- Admin hooks ---

export function useAllFormulas() {
  return useQuery({
    queryKey: formulaKeys.admin(),
    queryFn: fetchAllFormulas,
    select: (data) => data.formulas,
  });
}

export function useFormulaVersions(key: string, enabled = true) {
  return useQuery({
    queryKey: formulaKeys.versions(key),
    queryFn: () => fetchFormulaVersions(key),
    enabled,
  });
}

export function useUpdateFormula() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      key,
      body,
    }: {
      key: string;
      body: FormulaUpdateRequest;
    }) => updateFormula(key, body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: formulaKeys.all });
    },
  });
}

export function useRevertFormula() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      key,
      targetVersion,
    }: {
      key: string;
      targetVersion: number;
    }) => revertFormula(key, targetVersion),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: formulaKeys.all });
    },
  });
}

export function usePreviewFormula() {
  return useMutation({
    mutationFn: ({ key, body }: { key: string; body: FormulaPreviewRequest }) =>
      previewFormula(key, body),
  });
}
