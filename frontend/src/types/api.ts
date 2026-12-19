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

export type AnalyticsWindow = "24h" | "7d" | "30d" | "90d";

export interface OverviewTrendPoint {
  bucket: string;
  avg_latency_ms: number | null;
  uptime_pct: number | null;
  checks: number;
}

export interface OverviewAnalytics {
  total_monitors: number;
  operational: number;
  degraded: number;
  down: number;
  paused: number;
  unknown: number;
  open_incidents: number;
  overall_availability_24h: number | null;
  avg_response_time_ms: number | null;
  response_trend: OverviewTrendPoint[];
}

export interface MonitorTrendPoint {
  bucket: string;
  avg_latency_ms: number | null;
  p95_latency_ms: number | null;
  uptime_pct: number | null;
  checks: number;
}

export interface MonitorAnalytics {
  monitor_id: string;
  monitor_name: string;
  window: AnalyticsWindow;
  uptime_24h: number | null;
  uptime_7d: number | null;
  uptime_30d: number | null;
  uptime_90d: number | null;
  avg_latency_ms: number | null;
  p50_latency_ms: number | null;
  p95_latency_ms: number | null;
  p99_latency_ms: number | null;
  incident_frequency: number;
  mttd_seconds: number | null;
  mttr_seconds: number | null;
  total_downtime_seconds: number;
  series: MonitorTrendPoint[];
}

export type AlertRuleType =
  "monitor_down" | "monitor_recovered" | "latency_threshold" | "tls_expiring";
export type AlertChannel = "in_app" | "email";

export interface AlertRule {
  id: string;
  user_id: string;
  monitor_id: string | null;
  rule_type: AlertRuleType;
  channel: AlertChannel;
  target_config: Record<string, unknown>;
  threshold_value: number | null;
  cooldown_minutes: number;
  is_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface NotificationItem {
  id: string;
  user_id: string;
  alert_rule_id: string | null;
  monitor_id: string | null;
  incident_id: string | null;
  channel: string;
  event_type: string;
  title: string;
  message: string;
  delivery_status: string;
  error_detail: string | null;
  sent_at: string | null;
  acknowledged_at: string | null;
  created_at: string;
}

export type DiagnosticSeverity = "info" | "warning" | "critical";

export interface DiagnosticFinding {
  code: string;
  severity: DiagnosticSeverity;
  title: string;
  detail: string;
}

export interface ConnectionTiming {
  dns_time_ms: number | null;
  connect_time_ms: number | null;
  tls_time_ms: number | null;
  ttfb_ms: number | null;
  total_time_ms: number | null;
}

export interface NetworkIntelligence {
  monitor_id: string;
  monitor_name: string;
  url: string;
  checked_at: string | null;
  http_status_code: number | null;
  resolved_ip: string | null;
  dns_records: Record<string, string[]> | null;
  tls_valid: boolean | null;
  tls_issuer: string | null;
  tls_expires_at: string | null;
  tls_days_remaining: number | null;
  redirect_count: number;
  redirect_chain: Array<{ url: string; status_code: number; duration_ms: number }>;
  timing: ConnectionTiming;
  findings: DiagnosticFinding[];
}

export type SimulationScenario =
  "http_200" | "http_404" | "http_500" | "http_503" | "slow" | "timeout" | "outage" | "recovery";

export interface MaintenanceAnnouncement {
  title: string;
  message: string;
  status: "scheduled" | "in_progress" | "completed";
  scheduled_start?: string | null;
  scheduled_end?: string | null;
}

export interface StatusPageMonitorEntry {
  monitor_id: string;
  group_name: string;
  display_name: string | null;
  display_order: number;
}

export interface StatusPageItem {
  id: string;
  user_id: string;
  slug: string;
  title: string;
  description: string | null;
  is_public: boolean;
  maintenance_announcements: MaintenanceAnnouncement[];
  monitors: StatusPageMonitorEntry[];
  created_at: string;
  updated_at: string;
}

export interface PublicServiceEntry {
  name: string;
  group_name: string;
  status: string;
  uptime_30d: number | null;
  recent_statuses: string[];
}

export interface PublicIncidentEntry {
  title: string;
  status: string;
  severity: string;
  started_at: string;
  resolved_at: string | null;
  downtime_seconds: number | null;
}

export interface PublicStatusPage {
  slug: string;
  title: string;
  description: string | null;
  overall_status: string;
  maintenance_announcements: MaintenanceAnnouncement[];
  services: PublicServiceEntry[];
  recent_incidents: PublicIncidentEntry[];
}
