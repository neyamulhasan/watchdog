import type {
  APIErrorPayload,
  APIKeyCreated,
  APIKeyItem,
  AlertChannel,
  AlertRule,
  AlertRuleType,
  AnalyticsWindow,
  Incident,
  IncidentDetail,
  IncidentEvent,
  Monitor,
  MonitorAnalytics,
  MonitorCheck,
  MonitorCreateInput,
  NetworkIntelligence,
  NotificationItem,
  OverviewAnalytics,
  PaginatedResponse,
  PublicStatusPage,
  SimulationScenario,
  StatusPageItem,
  StatusPageMonitorEntry,
  TokenResponse,
  TriggerCheckResponse,
  UserSummary,
} from "@/types/api";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(status: number, payload: APIErrorPayload) {
    super(payload.message);
    this.status = status;
    this.code = payload.code;
  }
}

let inMemoryToken: string | null = null;

export function setAccessToken(token: string | null): void {
  inMemoryToken = token;
}

export function getAccessToken(): string | null {
  return inMemoryToken;
}

async function parseError(resp: Response): Promise<ApiError> {
  try {
    const body = (await resp.json()) as Partial<APIErrorPayload>;
    return new ApiError(resp.status, {
      code: body.code ?? "HTTP_ERROR",
      message: body.message ?? resp.statusText,
      details: body.details,
    });
  } catch {
    return new ApiError(resp.status, {
      code: "HTTP_ERROR",
      message: resp.statusText || "Request failed",
    });
  }
}

async function refreshAccessToken(): Promise<string | null> {
  const resp = await fetch(`${API_BASE_URL}/auth/refresh`, {
    method: "POST",
    credentials: "include",
  });
  if (!resp.ok) {
    inMemoryToken = null;
    return null;
  }
  const data = (await resp.json()) as { access_token: string };
  inMemoryToken = data.access_token;
  return data.access_token;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  retryOnUnauthorized = true,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (inMemoryToken) {
    headers.set("Authorization", `Bearer ${inMemoryToken}`);
  }

  const resp = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (resp.status === 401 && retryOnUnauthorized && !path.startsWith("/auth/")) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      return apiRequest<T>(path, options, false);
    }
  }

  if (!resp.ok) {
    throw await parseError(resp);
  }

  if (resp.status === 204) {
    return undefined as T;
  }
  return (await resp.json()) as T;
}

export const authApi = {
  login: (email: string, password: string) =>
    apiRequest<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (email: string, full_name: string, password: string) =>
    apiRequest<TokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name, password }),
    }),
  demoLogin: () =>
    apiRequest<TokenResponse>("/auth/demo", {
      method: "POST",
    }),
  logout: () =>
    apiRequest<void>("/auth/logout", {
      method: "POST",
    }),
  me: () => apiRequest<UserSummary>("/users/me"),
  updateMe: (full_name: string) =>
    apiRequest<UserSummary>("/users/me", {
      method: "PATCH",
      body: JSON.stringify({ full_name }),
    }),
  listApiKeys: () => apiRequest<APIKeyItem[]>("/users/me/api-keys"),
  createApiKey: (name: string, scopes: string[]) =>
    apiRequest<APIKeyCreated>("/users/me/api-keys", {
      method: "POST",
      body: JSON.stringify({ name, scopes }),
    }),
  revokeApiKey: (id: string) =>
    apiRequest<void>(`/users/me/api-keys/${id}`, {
      method: "DELETE",
    }),
};

export const monitorsApi = {
  list: (params?: { search?: string; status?: string }) => {
    const query = new URLSearchParams();
    if (params?.search) query.set("search", params.search);
    if (params?.status) query.set("status", params.status);
    const qs = query.toString();
    return apiRequest<PaginatedResponse<Monitor>>(`/monitors${qs ? `?${qs}` : ""}`);
  },
  create: (input: MonitorCreateInput) =>
    apiRequest<Monitor>("/monitors", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  update: (id: string, input: Partial<MonitorCreateInput>) =>
    apiRequest<Monitor>(`/monitors/${id}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  remove: (id: string) =>
    apiRequest<void>(`/monitors/${id}`, {
      method: "DELETE",
    }),
  pause: (id: string) =>
    apiRequest<Monitor>(`/monitors/${id}/pause`, {
      method: "POST",
    }),
  resume: (id: string) =>
    apiRequest<Monitor>(`/monitors/${id}/resume`, {
      method: "POST",
    }),
  get: (id: string) => apiRequest<Monitor>(`/monitors/${id}`),
  trigger: (id: string) =>
    apiRequest<TriggerCheckResponse>(`/monitors/${id}/trigger`, {
      method: "POST",
    }),
  checks: (id: string, limit = 25) =>
    apiRequest<PaginatedResponse<MonitorCheck>>(`/monitors/${id}/checks?limit=${limit}`),
};

export const incidentsApi = {
  list: (params?: { status?: string; limit?: number }) => {
    const query = new URLSearchParams();
    if (params?.status) query.set("status", params.status);
    if (params?.limit) query.set("limit", String(params.limit));
    const qs = query.toString();
    return apiRequest<PaginatedResponse<Incident>>(`/incidents${qs ? `?${qs}` : ""}`);
  },
  get: (id: string) => apiRequest<IncidentDetail>(`/incidents/${id}`),
  acknowledge: (id: string, note?: string) =>
    apiRequest<IncidentDetail>(`/incidents/${id}/acknowledge`, {
      method: "POST",
      body: note ? JSON.stringify({ note }) : undefined,
    }),
  addNote: (id: string, message: string) =>
    apiRequest<IncidentEvent>(`/incidents/${id}/notes`, {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
  resolve: (id: string, note?: string) =>
    apiRequest<IncidentDetail>(`/incidents/${id}/resolve`, {
      method: "POST",
      body: note ? JSON.stringify({ note }) : undefined,
    }),
};

export const analyticsApi = {
  overview: (includeSimulated = false) =>
    apiRequest<OverviewAnalytics>(`/analytics/overview?include_simulated=${includeSimulated}`),
  monitor: (monitorId: string, window: AnalyticsWindow, includeSimulated = false) =>
    apiRequest<MonitorAnalytics>(
      `/analytics/monitors/${monitorId}?window=${window}&include_simulated=${includeSimulated}`,
    ),
};

export const alertsApi = {
  listRules: () => apiRequest<AlertRule[]>("/alerts/rules"),
  createRule: (input: {
    monitor_id: string | null;
    rule_type: AlertRuleType;
    channel: AlertChannel;
    target_config?: Record<string, unknown>;
    threshold_value?: number | null;
    cooldown_minutes?: number;
  }) =>
    apiRequest<AlertRule>("/alerts/rules", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  updateRule: (id: string, input: { is_enabled?: boolean }) =>
    apiRequest<AlertRule>(`/alerts/rules/${id}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  deleteRule: (id: string) =>
    apiRequest<void>(`/alerts/rules/${id}`, {
      method: "DELETE",
    }),
  listNotifications: () => apiRequest<PaginatedResponse<NotificationItem>>("/alerts/notifications"),
  acknowledgeNotification: (id: string) =>
    apiRequest<NotificationItem>(`/alerts/notifications/${id}/acknowledge`, {
      method: "POST",
    }),
};

export const networkIntelApi = {
  get: (monitorId: string) => apiRequest<NetworkIntelligence>(`/network-intelligence/${monitorId}`),
  inspect: (monitorId: string) =>
    apiRequest<NetworkIntelligence>(`/network-intelligence/${monitorId}/inspect`, {
      method: "POST",
    }),
};

export const simulationApi = {
  createMonitor: (input: { name: string; scenario: SimulationScenario }) =>
    apiRequest<Monitor>("/simulation/monitors", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  switchScenario: (monitorId: string, scenario: SimulationScenario) =>
    apiRequest<Monitor>(`/simulation/monitors/${monitorId}/scenario`, {
      method: "POST",
      body: JSON.stringify({ scenario, run_check_now: true }),
    }),
};

export const statusPagesApi = {
  list: () => apiRequest<StatusPageItem[]>("/status-pages"),
  create: (input: {
    slug: string;
    title: string;
    description?: string | null;
    is_public: boolean;
    monitors: StatusPageMonitorEntry[];
    maintenance_announcements?: Array<{ title: string; message: string; status: "scheduled" }>;
  }) =>
    apiRequest<StatusPageItem>("/status-pages", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  update: (id: string, input: { is_public?: boolean }) =>
    apiRequest<StatusPageItem>(`/status-pages/${id}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  remove: (id: string) =>
    apiRequest<void>(`/status-pages/${id}`, {
      method: "DELETE",
    }),
  getPublic: (slug: string) =>
    apiRequest<PublicStatusPage>(`/status-pages/public/${slug}`, {}, false),
};
