import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "@/components/Layout";
import { AuthProvider, useAuth } from "@/lib/auth";
import { AlertsPage } from "@/pages/AlertsPage";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { IncidentDetailsPage } from "@/pages/IncidentDetailsPage";
import { IncidentsPage } from "@/pages/IncidentsPage";
import { LoginPage } from "@/pages/LoginPage";
import { MonitorDetailsPage } from "@/pages/MonitorDetailsPage";
import { MonitorsPage } from "@/pages/MonitorsPage";
import { NetworkIntelPage } from "@/pages/NetworkIntelPage";
import { PublicStatusPage } from "@/pages/PublicStatusPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { SimulationLabPage } from "@/pages/SimulationLabPage";
import { StatusPagesManagePage } from "@/pages/StatusPagesManagePage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 15_000,
    },
  },
});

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
