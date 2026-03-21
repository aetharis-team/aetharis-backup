// -- Enums / literal unions --------------------------------------------------

export type POIStatus = "new" | "reviewed" | "archived" | "false_positive";
export type RulePriority = "low" | "medium" | "high" | "critical";
export type TabId = "scan" | "pois" | "rules" | "stats" | "options";

// -- Request types -----------------------------------------------------------

export interface RuleCondition {
  _id?: string;
  field: string;
  operator: string;
  value?: number | number[] | boolean | null;
  catalog?: string;
}

export interface RuleCreate {
  name: string;
  description?: string;
  conditions: RuleCondition[];
  priority: RulePriority;
  tags: string[];
}

export interface RuleUpdate {
  name?: string;
  description?: string;
  conditions?: RuleCondition[];
  priority?: RulePriority;
  enabled?: boolean;
  tags?: string[];
}

export interface ScanRequest {
  target?: string;
  ra?: number;
  dec?: number;
  radius_deg?: number;
  match_external?: boolean;
}

export interface StatusUpdateRequest {
  status: POIStatus;
  notes?: string;
}

// -- Response types ----------------------------------------------------------

export interface ExternalMatch {
  external_id: string;
  source: string;
  name: string;
  object_type?: string;
  separation_arcsec: number;
  confidence: number;
}

export interface RuleResponse {
  id: string;
  name: string;
  description?: string;
  conditions: Record<string, unknown>[];
  priority: string;
  enabled: boolean;
  is_preset: boolean;
  tags: string[];
  created_at: string;
  updated_at?: string;
}

export interface POIResponse {
  id: string;
  source_id: string;
  rule_id: string;
  rule_name: string;
  status: string;
  score: number;
  ra: number;
  dec: number;
  source_data: Record<string, unknown>;
  anomalies: Record<string, unknown>[];
  interpretation?: string;
  notes?: string;
  region?: string;
  created_at: string;
  updated_at?: string;
  external_matches?: ExternalMatch[];
}

export interface POIListResponse {
  total: number;
  pois: POIResponse[];
}

export interface ScanResponse {
  success: boolean;
  sources_scanned: number;
  anomalies_found: number;
  pois_found: number;
  pois: POIResponse[];
}

export interface StatsResponse {
  total: number;
  by_status: Record<string, number>;
  avg_score: number;
  high_priority?: number;
  rules: Record<string, unknown>;
}

export interface InterpretResponse {
  success: boolean;
  interpretation?: string;
  error?: string;
}

// -- Batch types -------------------------------------------------------------

export interface BatchPOIItem {
  source_id: string;
  ra: number;
  dec: number;
  rule_id: string;
  rule_name: string;
  score?: number;
  source_data?: Record<string, unknown>;
  anomalies?: Record<string, unknown>[];
}

export interface BatchCreateResponse {
  success: boolean;
  created: number;
  failed: number;
}
