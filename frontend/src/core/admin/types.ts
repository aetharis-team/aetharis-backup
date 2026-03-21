export interface PipelineRun {
  id: string;
  source: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  records_fetched: number;
  error_message: string | null;
  triggered_by: string;
}

export interface PipelineJobStatus {
  job_id: string;
  name: string;
  next_run_time: string | null;
}

export interface PipelineHistoryResponse {
  runs: PipelineRun[];
  total: number;
}

export interface DataSourceHealth {
  source: string;
  healthy: boolean;
  latency_ms: number | null;
  last_checked: string;
  error: string | null;
}

export interface CacheStats {
  hits: number;
  misses: number;
  sets: number;
  key_count: number;
}

export interface AdminUser {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface UserListResponse {
  users: AdminUser[];
  total: number;
}

export interface ModuleUsageResponse {
  modules: Record<string, Record<string, number>>;
}

export interface GdprUser {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
  consented_at: string | null;
  newsletter_opt_in: boolean;
  deletion_requested_at: string;
}

export interface PendingDeletionsResponse {
  users: GdprUser[];
}
