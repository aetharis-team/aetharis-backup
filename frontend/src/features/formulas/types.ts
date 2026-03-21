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

export interface FormulaVersionResponse {
  id: string;
  formula_id: string;
  version: number;
  expression: string;
  parameters: Record<string, unknown>;
  latex: string;
  change_summary: string;
  created_at: string;
}

export interface FormulaVersionListResponse {
  versions: FormulaVersionResponse[];
  current_version: number;
}

export interface FormulaUpdateRequest {
  expression: string;
  latex?: string;
  change_summary: string;
}

export interface FormulaPreviewRequest {
  variables: Record<string, number>;
  expression_override?: string;
}

export interface FormulaPreviewResponse {
  result: number;
  expression: string;
  variables: Record<string, number>;
}

export interface ParameterSpec {
  default?: number;
  min?: number;
  max?: number;
  step?: number;
  unit?: string;
  color?: string;
}
