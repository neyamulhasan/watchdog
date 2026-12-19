import { lazy, Suspense } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "@/components/Layout";
import { AuthProvider, useAuth } from "@/lib/auth";
import { LoginPage } from "@/pages/LoginPage";
import { PublicStatusPage } from "@/pages/PublicStatusPage";

const DashboardPage = lazy(() =>
  import("@/pages/DashboardPage").then((m) => ({ default: m.DashboardPage })),
);
const MonitorsPage = lazy(() =>
  import("@/pages/MonitorsPage").then((m) => ({ default: m.MonitorsPage })),
);
const MonitorDetailsPage = lazy(() =>
  import("@/pages/MonitorDetailsPage").then((m) => ({ default: m.MonitorDetailsPage })),
);
const IncidentsPage = lazy(() =>
  import("@/pages/IncidentsPage").then((m) => ({ default: m.IncidentsPage })),
);
const IncidentDetailsPage = lazy(() =>
  import("@/pages/IncidentDetailsPage").then((m) => ({ default: m.IncidentDetailsPage })),
);
const AnalyticsPage = lazy(() =>
  import("@/pages/AnalyticsPage").then((m) => ({ default: m.AnalyticsPage })),
);
const NetworkIntelPage = lazy(() =>
  import("@/pages/NetworkIntelPage").then((m) => ({ default: m.NetworkIntelPage })),
);
const AlertsPage = lazy(() =>
  import("@/pages/AlertsPage").then((m) => ({ default: m.AlertsPage })),
);
const StatusPagesManagePage = lazy(() =>
  import("@/pages/StatusPagesManagePage").then((m) => ({ default: m.StatusPagesManagePage })),
);
const SimulationLabPage = lazy(() =>
  import("@/pages/SimulationLabPage").then((m) => ({ default: m.SimulationLabPage })),
);
const SettingsPage = lazy(() =>
  import("@/pages/SettingsPage").then((m) => ({ default: m.SettingsPage })),
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 15_000,
    },
  },
});

function PageLoader() {
  return <div className="p-6 text-sm text-zinc-400">Loading view...</div>;
}

function AppRoutes() {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#0b0d10] text-sm text-zinc-400">
        Loading WatchDog...
      </div>
    );
  }

  if (!user) {
    return (
      <Routes>
        <Route path="/status/:slug" element={<PublicStatusPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route path="/status/:slug" element={<PublicStatusPage />} />
        <Route element={<Layout />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/monitors" element={<MonitorsPage />} />
          <Route path="/monitors/:monitorId" element={<MonitorDetailsPage />} />
          <Route path="/incidents" element={<IncidentsPage />} />
          <Route path="/incidents/:incidentId" element={<IncidentDetailsPage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="/network-intelligence" element={<NetworkIntelPage />} />
          <Route path="/alerts" element={<AlertsPage />} />
          <Route path="/status-pages" element={<StatusPagesManagePage />} />
          <Route path="/simulation" element={<SimulationLabPage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}
