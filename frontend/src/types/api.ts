export type MonitorStatus = "operational" | "degraded" | "down" | "paused" | "unknown";

export type HTTPMethod = "GET" | "HEAD" | "POST" | "PUT" | "PATCH" | "DELETE" | "OPTIONS";

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_demo: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserSummary;
}

export interface Monitor {
  id: string;
  user_id: string;
  name: string;
  url: string;
  http_method: HTTPMethod;
  interval_seconds: number;
  timeout_ms: number;
  expected_status_codes: number[];
  headers: Record<string, string>;
  follow_redirects: boolean;
  max_redirects: number;
  verify_tls: boolean;
  failure_threshold: number;
  recovery_threshold: number;
  degraded_latency_ms: number | null;
  is_active: boolean;
  is_simulated: boolean;
  simulation_scenario: string | null;
  current_status: MonitorStatus;
  consecutive_failures: number;
  consecutive_successes: number;
  next_check_at: string;
  last_checked_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface MonitorCreateInput {
  name: string;
  url: string;
  http_method: HTTPMethod;
  interval_seconds: number;
  timeout_ms: number;
  expected_status_codes: number[];
  headers?: Record<string, string>;
}

export interface PaginatedResponse<T> {
  items: T[];
  next_cursor: string | null;
  has_more: boolean;
  total: number | null;
}

export interface APIKeyItem {
  id: string;
  name: string;
  key_prefix: string;
  scopes: string[];
  last_used_at: string | null;
  expires_at: string | null;
  created_at: string;
}

export interface APIKeyCreated extends APIKeyItem {
  secret_key: string;
}

export interface APIErrorPayload {
  code: string;
  message: string;
  details?: Array<{ field: string; reason: string }>;
}

export interface MonitorCheck {
  id: number;
  monitor_id: string;
  checked_at: string;
  scheduled_at: string;
  status: "up" | "degraded" | "down";
  http_status_code: number | null;
  dns_time_ms: number | null;
  connect_time_ms: number | null;
  tls_time_ms: number | null;
  ttfb_ms: number | null;
  total_time_ms: number;
  response_size_bytes: number | null;
  resolved_ip: string | null;
  redirect_count: number;
  tls_valid: boolean | null;
  tls_expires_at: string | null;
  tls_issuer: string | null;
  error_category: string | null;
  error_message: string | null;
  is_simulated: boolean;
  worker_id: string | null;
}

export interface TriggerCheckResponse {
  mode: string;
  check: MonitorCheck | null;
  task_id: string | null;
}

export type IncidentStatus = "open" | "acknowledged" | "resolved";
export type IncidentSeverity = "minor" | "major" | "critical";

export interface IncidentEvent {
  id: string;
  incident_id: string;
  event_type: string;
  actor_user_id: string | null;
  message: string;
  extra_metadata: Record<string, unknown> | null;
  created_at: string;
}

export interface Incident {
  id: string;
  monitor_id: string;
  monitor_name: string | null;
  status: IncidentStatus;
  severity: IncidentSeverity;
  title: string;
  failure_summary: string;
  started_at: string;
  acknowledged_at: string | null;
  acknowledged_by: string | null;
  resolved_at: string | null;
  downtime_seconds: number | null;
  is_simulated: boolean;
  created_at: string;
  updated_at: string;
}

export interface IncidentDetail extends Incident {
  events: IncidentEvent[];
}
