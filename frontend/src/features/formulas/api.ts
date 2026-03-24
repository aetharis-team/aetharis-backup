import { isAxiosError } from "axios";
import { apiClient } from "@/api/client";
import type {
  FormulaListResponse,
  FormulaResponse,
  FormulaUpdateRequest,
  FormulaVersionListResponse,
  UserFormulaOverrideResponse,
  FormulaPreviewRequest,
  FormulaPreviewResponse,
} from "@/api/types";

export async function fetchModuleFormulas(
  module: string,
): Promise<FormulaListResponse> {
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

export async function fetchFormula(key: string): Promise<FormulaResponse> {
  const { data } = await apiClient.get<FormulaResponse>(
    `/formulas/by-key/${encodeURIComponent(key)}`,
  );
  return data;
}

export async function fetchUserOverrides(): Promise<
  UserFormulaOverrideResponse[]
> {
  const { data } = await apiClient.get<UserFormulaOverrideResponse[]>(
    "/formulas/my-overrides",
  );
  return data;
}

export async function fetchUserOverride(
  key: string,
): Promise<UserFormulaOverrideResponse | null> {
  try {
    const { data } = await apiClient.get<UserFormulaOverrideResponse>(
      `/formulas/by-key/${encodeURIComponent(key)}/my-override`,
    );
    return data;
  } catch (err) {
    if (isAxiosError(err) && err.response?.status === 404) return null;
    throw err;
  }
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
  body: FormulaUpdateRequest,
): Promise<FormulaResponse> {
  const { data } = await apiClient.patch<FormulaResponse>(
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

export async function previewFormula(
  key: string,
  body: FormulaPreviewRequest,
): Promise<FormulaPreviewResponse> {
  const { data } = await apiClient.post<FormulaPreviewResponse>(
    `/formulas/by-key/${encodeURIComponent(key)}/preview`,
    body,
  );
  return data;
}
