import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { StatusBadge } from "@/components/StatusBadge";
import { AuthProvider } from "@/lib/auth";
import { AlertsPage } from "@/pages/AlertsPage";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { IncidentDetailsPage } from "@/pages/IncidentDetailsPage";
import { LoginPage } from "@/pages/LoginPage";
import { MonitorDetailsPage } from "@/pages/MonitorDetailsPage";
import { NetworkIntelPage } from "@/pages/NetworkIntelPage";
import { PublicStatusPage } from "@/pages/PublicStatusPage";
import { SimulationLabPage } from "@/pages/SimulationLabPage";

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    authApi: {
      ...actual.authApi,
      me: vi.fn().mockRejectedValue(new Error("Unauthorized")),
    },
    monitorsApi: {
      ...actual.monitorsApi,
      list: vi.fn().mockResolvedValue({
        items: [
          {
            id: "mon-1",
            user_id: "usr-1",
            name: "API Gateway",
            url: "https://api.example.com/health",
            http_method: "GET",
            interval_seconds: 60,
            timeout_ms: 10000,
            expected_status_codes: [200],
            headers: {},
            follow_redirects: true,
            max_redirects: 5,
            verify_tls: true,
            failure_threshold: 3,
            recovery_threshold: 2,
            degraded_latency_ms: null,
            is_active: true,
            is_simulated: false,
            simulation_scenario: null,
            current_status: "operational",
            consecutive_failures: 0,
            consecutive_successes: 1,
            next_check_at: "2026-12-19T10:00:00Z",
            last_checked_at: "2026-12-19T09:59:00Z",
            created_at: "2026-12-19T09:00:00Z",
            updated_at: "2026-12-19T09:59:00Z",
          },
        ],
        next_cursor: null,
        has_more: false,
        total: 1,
      }),
      get: vi.fn().mockResolvedValue({
        id: "mon-1",
        user_id: "usr-1",
        name: "API Gateway",
        url: "https://api.example.com/health",
        http_method: "GET",
        interval_seconds: 60,
        timeout_ms: 10000,
        expected_status_codes: [200],
        headers: {},
        follow_redirects: true,
        max_redirects: 5,
        verify_tls: true,
        failure_threshold: 3,
        recovery_threshold: 2,
        degraded_latency_ms: null,
        is_active: true,
        is_simulated: false,
        simulation_scenario: null,
        current_status: "operational",
        consecutive_failures: 0,
        consecutive_successes: 1,
        next_check_at: "2026-12-19T10:00:00Z",
        last_checked_at: "2026-12-19T09:59:00Z",
        created_at: "2026-12-19T09:00:00Z",
        updated_at: "2026-12-19T09:59:00Z",
      }),
      checks: vi.fn().mockResolvedValue({
        items: [
          {
            id: 1,
            monitor_id: "mon-1",
            checked_at: "2026-12-19T09:59:00Z",
            scheduled_at: "2026-12-19T09:59:00Z",
            status: "up",
            http_status_code: 200,
            dns_time_ms: 4.1,
            connect_time_ms: 11.2,
            tls_time_ms: 15.8,
            ttfb_ms: 33.4,
            total_time_ms: 42.0,
            response_size_bytes: 512,
            resolved_ip: "93.184.216.34",
            redirect_count: 0,
            tls_valid: true,
            tls_expires_at: null,
            tls_issuer: "CN=Example CA",
            error_category: null,
            error_message: null,
            is_simulated: false,
            worker_id: "celery-1",
          },
        ],
        next_cursor: null,
        has_more: false,
        total: 1,
      }),
    },
    incidentsApi: {
      ...actual.incidentsApi,
      get: vi.fn().mockResolvedValue({
        id: "inc-1",
        monitor_id: "mon-1",
        monitor_name: "API Gateway",
        status: "open",
        severity: "critical",
        title: "API Gateway is down",
        failure_summary: "Expected HTTP 200, got 503",
        started_at: "2026-12-19T09:55:00Z",
        acknowledged_at: null,
        acknowledged_by: null,
        resolved_at: null,
        downtime_seconds: null,
        is_simulated: false,
        created_at: "2026-12-19T09:55:00Z",
        updated_at: "2026-12-19T09:55:00Z",
        events: [
          {
            id: "ev-1",
            incident_id: "inc-1",
            event_type: "confirmed",
            actor_user_id: null,
            message: "Failure confirmed after 3 consecutive failed checks",
            extra_metadata: null,
            created_at: "2026-12-19T09:55:00Z",
          },
        ],
      }),
    },
    analyticsApi: {
      ...actual.analyticsApi,
      monitor: vi.fn().mockResolvedValue({
        monitor_id: "mon-1",
        monitor_name: "API Gateway",
        window: "24h",
        uptime_24h: 99.5,
        uptime_7d: 99.8,
        uptime_30d: 99.9,
        uptime_90d: 99.9,
        avg_latency_ms: 45.2,
        p50_latency_ms: 40.0,
        p95_latency_ms: 88.0,
        p99_latency_ms: 120.0,
        incident_frequency: 1,
        mttd_seconds: 12.0,
        mttr_seconds: 45.0,
        total_downtime_seconds: 45,
        series: [],
      }),
    },
    alertsApi: {
      ...actual.alertsApi,
      listRules: vi.fn().mockResolvedValue([]),
      listNotifications: vi.fn().mockResolvedValue({
        items: [
          {
            id: "notif-1",
            user_id: "usr-1",
            alert_rule_id: "rule-1",
            monitor_id: "mon-1",
            incident_id: "inc-1",
            channel: "in_app",
            event_type: "monitor_down",
            title: "API Gateway is DOWN",
            message: "HTTP 503 received",
            delivery_status: "sent",
            error_detail: null,
            sent_at: "2026-12-19T09:55:00Z",
            acknowledged_at: null,
            created_at: "2026-12-19T09:55:00Z",
          },
        ],
        next_cursor: null,
        has_more: false,
        total: 1,
      }),
    },
    networkIntelApi: {
      ...actual.networkIntelApi,
      get: vi.fn().mockResolvedValue({
        monitor_id: "mon-1",
        monitor_name: "API Gateway",
        url: "https://api.example.com/health",
        checked_at: "2026-12-19T09:59:00Z",
        http_status_code: 200,
        resolved_ip: "93.184.216.34",
        dns_records: { a: ["93.184.216.34"], aaaa: [], cname: [] },
        tls_valid: true,
        tls_issuer: "CN=Example CA",
        tls_expires_at: "2027-03-01T00:00:00Z",
        tls_days_remaining: 72,
        redirect_count: 0,
        redirect_chain: [],
        timing: {
          dns_time_ms: 4.1,
          connect_time_ms: 11.2,
          tls_time_ms: 15.8,
          ttfb_ms: 33.4,
          total_time_ms: 42.0,
        },
        findings: [
          {
            code: "HEALTHY_CONNECTION",
            severity: "info",
            title: "Healthy network & TLS profile",
            detail: "DNS, TCP, TLS, and HTTP response metrics are within healthy thresholds.",
          },
        ],
      }),
    },
    statusPagesApi: {
      ...actual.statusPagesApi,
      getPublic: vi.fn().mockResolvedValue({
        slug: "acme-status",
        title: "Acme Platform Status",
        description: "Live service availability",
        overall_status: "operational",
        maintenance_announcements: [
          {
            title: "Scheduled DB Upgrade",
            message: "Zero-downtime rolling window",
            status: "scheduled",
          },
        ],
        services: [
          {
            name: "Public Gateway",
            group_name: "Core Services",
            status: "operational",
            uptime_30d: 99.98,
            recent_statuses: ["up"],
          },
        ],
        recent_incidents: [],
      }),
    },
  };
});

describe("StatusBadge", () => {
  it("renders operational and down labels", () => {
    render(
      <div>
        <StatusBadge status="operational" />
        <StatusBadge status="down" />
      </div>,
    );
    expect(screen.getByText("Operational")).toBeInTheDocument();
    expect(screen.getByText("Down")).toBeInTheDocument();
  });
});

describe("LoginPage", () => {
  it("renders one-click demo option and sign-in form", () => {
    render(
      <AuthProvider>
        <LoginPage />
      </AuthProvider>,
    );
    expect(screen.getByRole("button", { name: /explore live demo/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });
});

describe("MonitorDetailsPage", () => {
  it("renders timing breakdown and recent check history", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={["/monitors/mon-1"]}>
          <Routes>
            <Route path="/monitors/:monitorId" element={<MonitorDetailsPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText("API Gateway")).toBeInTheDocument();
    expect(await screen.findByText("15.8 ms")).toBeInTheDocument();
    expect((await screen.findAllByText("42 ms")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("button", { name: /run check now/i })).toBeInTheDocument();
  });
});

describe("IncidentDetailsPage", () => {
  it("renders incident timeline and acknowledge action", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={["/incidents/inc-1"]}>
          <Routes>
            <Route path="/incidents/:incidentId" element={<IncidentDetailsPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText("API Gateway is down")).toBeInTheDocument();
    expect(
      await screen.findByText("Failure confirmed after 3 consecutive failed checks"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /acknowledge/i })).toBeInTheDocument();
  });
});

describe("AnalyticsPage & AlertsPage", () => {
  it("renders uptime/latency metrics on AnalyticsPage", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <AnalyticsPage />
      </QueryClientProvider>,
    );
    expect(await screen.findByText("99.50%")).toBeInTheDocument();
    expect(await screen.findByText("88.0 ms")).toBeInTheDocument();
  });

  it("renders alert rules form and notifications on AlertsPage", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <AlertsPage />
      </QueryClientProvider>,
    );
    expect(await screen.findByText("API Gateway is DOWN")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /add rule/i })).toBeInTheDocument();
  });

  it("renders DNS, TLS, and diagnostic findings on NetworkIntelPage", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <NetworkIntelPage />
      </QueryClientProvider>,
    );
    expect(await screen.findByText("Healthy network & TLS profile")).toBeInTheDocument();
    expect(await screen.findByText("93.184.216.34")).toBeInTheDocument();
    expect(screen.getByText("72d")).toBeInTheDocument();
  });

  it("renders Simulation Lab launcher and scenario switcher", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <SimulationLabPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText("Simulation Lab")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /launch & probe/i })).toBeInTheDocument();
  });

  it("renders sanitized PublicStatusPage", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={["/status/acme-status"]}>
          <Routes>
            <Route path="/status/:slug" element={<PublicStatusPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText("Acme Platform Status")).toBeInTheDocument();
    expect(await screen.findByText("Public Gateway")).toBeInTheDocument();
    expect(screen.getByText("Scheduled DB Upgrade")).toBeInTheDocument();
  });
});
