import { apiClient } from "./client";

export interface FormulaResponse {
  id: string;
  key: string;
  name: string;
  description: string;
  expression: string;
  parameters: Record<string, unknown>;
  latex: string;
  category: string;
  validity_range_min: number | null;
  validity_range_max: number | null;
  source: string;
  module: string;
  is_system: boolean;
  version: number;
  created_at: string;
  updated_at: string | null;
}

export interface FormulaListResponse {
  formulas: FormulaResponse[];
  total: number;
  offset: number;
  limit: number;
}

export interface UserFormulaOverrideResponse {
  id: string;
  user_id: string;
  formula_key: string;
  parameters: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface FormulaPreviewResponse {
  result: number;
  expression: string;
  variables: Record<string, unknown>;
}

export interface FormulaVersionResponse {
  id: string;
  formula_id: string;
  version: number;
  expression: string;
  parameters: Record<string, unknown>;
  latex: string;
  change_summary: string;
  changed_by: string | null;
  created_at: string;
}

export interface FormulaVersionListResponse {
  versions: FormulaVersionResponse[];
  current_version: number;
}

export async function fetchModuleFormulas(module: string): Promise<FormulaListResponse> {
  const { data } = await apiClient.get<FormulaListResponse>("/formulas", {
    params: { module, limit: 200 },
  });
  return data;
}

export async function fetchAllFormulas(): Promise<FormulaListResponse> {
  const { data } = await apiClient.get<FormulaListResponse>("/formulas", {
    params: { limit: 200 },
  });
  return data;
}

export async function fetchUserOverrides(): Promise<UserFormulaOverrideResponse[]> {
  const { data } = await apiClient.get<UserFormulaOverrideResponse[]>(
    "/formulas/my-overrides",
  );
  return data;
}

export async function updateUserOverride(
  key: string,
  parameters: Record<string, unknown>,
): Promise<UserFormulaOverrideResponse> {
  const { data } = await apiClient.put<UserFormulaOverrideResponse>(
    `/formulas/by-key/${encodeURIComponent(key)}/my-override`,
    { parameters },
  );
  return data;
}

export async function deleteUserOverride(key: string): Promise<void> {
  await apiClient.delete(
    `/formulas/by-key/${encodeURIComponent(key)}/my-override`,
  );
}

export async function previewFormula(
  key: string,
  variables: Record<string, unknown>,
  expressionOverride?: string,
): Promise<FormulaPreviewResponse> {
  const { data } = await apiClient.post<FormulaPreviewResponse>(
    `/formulas/by-key/${encodeURIComponent(key)}/preview`,
    { variables, expression_override: expressionOverride },
  );
  return data;
}

export async function fetchFormulaVersions(
  key: string,
): Promise<FormulaVersionListResponse> {
  const { data } = await apiClient.get<FormulaVersionListResponse>(
    `/formulas/by-key/${encodeURIComponent(key)}/versions`,
  );
  return data;
}

export async function updateFormula(
  key: string,
  body: Record<string, unknown>,
): Promise<FormulaResponse> {
  const { data } = await apiClient.put<FormulaResponse>(
    `/formulas/by-key/${encodeURIComponent(key)}`,
    body,
  );
  return data;
}

export async function revertFormula(
  key: string,
  targetVersion: number,
): Promise<FormulaResponse> {
  const { data } = await apiClient.post<FormulaResponse>(
    `/formulas/by-key/${encodeURIComponent(key)}/revert`,
    { target_version: targetVersion },
  );
  return data;
}
