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
