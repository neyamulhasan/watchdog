import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { StatusBadge } from "@/components/StatusBadge";
import { analyticsApi, incidentsApi, monitorsApi } from "@/lib/api";

export function DashboardPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["monitors"],
    queryFn: () => monitorsApi.list(),
  });
  const { data: incidentsData } = useQuery({
    queryKey: ["incidents", "recent"],
    queryFn: () => incidentsApi.list({ limit: 5 }),
  });
  const { data: overview } = useQuery({
    queryKey: ["analytics", "overview"],
    queryFn: () => analyticsApi.overview(true),
  });

  const monitors = data?.items ?? [];
  const recentIncidents = incidentsData?.items ?? [];
  const operational = monitors.filter((m) => m.current_status === "operational").length;
  const degraded = monitors.filter((m) => m.current_status === "degraded").length;
  const down = monitors.filter((m) => m.current_status === "down").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">Command Center</h1>
          <p className="text-sm text-zinc-400">
            Real-time monitor inventory and operational status summary.
          </p>
        </div>
        <Link
          to="/monitors"
          className="rounded-md bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-500"
        >
          Manage Monitors
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-6">
        {[
          { label: "Total Monitors", value: monitors.length, accent: "text-zinc-100" },
          { label: "Operational", value: operational, accent: "text-emerald-400" },
          { label: "Degraded", value: degraded, accent: "text-amber-400" },
          { label: "Down", value: down, accent: "text-red-400" },
          {
            label: "24h Availability",
            value:
              overview?.overall_availability_24h != null
                ? `${overview.overall_availability_24h.toFixed(1)}%`
                : "—",
            accent: "text-teal-300",
          },
          {
            label: "Avg Latency",
            value:
              overview?.avg_response_time_ms != null
                ? `${overview.avg_response_time_ms.toFixed(0)} ms`
                : "—",
            accent: "text-zinc-100",
          },
        ].map((card) => (
          <div key={card.label} className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
            <p className="text-xs font-medium uppercase tracking-wider text-zinc-400">
              {card.label}
            </p>
            <p className={`mt-2 text-2xl font-semibold ${card.accent}`}>
              {isLoading ? "—" : card.value}
            </p>
          </div>
        ))}
      </div>

      {overview && overview.response_trend.length > 0 && (
        <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-zinc-300">
            24h Response Time Trend
          </h2>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={overview.response_trend}>
                <CartesianGrid stroke="#1e242d" strokeDasharray="3 3" />
                <XAxis dataKey="bucket" stroke="#71717a" fontSize={11} />
                <YAxis stroke="#71717a" fontSize={11} unit="ms" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#12161c",
                    borderColor: "#1e242d",
                    color: "#f4f4f5",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="avg_latency_ms"
                  name="Avg Response (ms)"
                  stroke="#14b8a6"
                  fill="#14b8a6"
                  fillOpacity={0.15}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-zinc-300">
          Configured Monitors
        </h2>

        {error && <p className="text-sm text-red-400">Unable to load monitors right now.</p>}

        {!isLoading && monitors.length === 0 && (
          <p className="text-sm text-zinc-400">
            No monitors configured yet. Create your first HTTP/HTTPS monitor from the Monitors page.
          </p>
        )}

        <div className="divide-y divide-[#1e242d]">
          {monitors.map((monitor) => (
            <div
              key={monitor.id}
              className="flex flex-wrap items-center justify-between gap-3 py-3"
            >
              <div>
                <div className="flex items-center gap-2">
                  <Link
                    to={`/monitors/${monitor.id}`}
                    className="font-medium text-zinc-100 hover:text-teal-300 hover:underline"
                  >
                    {monitor.name}
                  </Link>
                  {monitor.is_simulated && (
                    <span className="rounded border border-sky-500/30 bg-sky-500/10 px-1.5 py-0.5 text-[10px] font-medium text-sky-300">
                      SIMULATED
                    </span>
                  )}
                </div>
                <p className="text-xs text-zinc-400">
                  {monitor.http_method} {monitor.url} · every {monitor.interval_seconds}s
                </p>
              </div>
              <StatusBadge status={monitor.current_status} />
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
            Recent Incidents
          </h2>
          <Link to="/incidents" className="text-xs text-teal-400 hover:underline">
            View all
          </Link>
        </div>

        {recentIncidents.length === 0 ? (
          <p className="text-sm text-zinc-400">No incidents recorded.</p>
        ) : (
          <div className="divide-y divide-[#1e242d]">
            {recentIncidents.map((inc) => (
              <div key={inc.id} className="flex items-center justify-between py-2.5 text-sm">
                <div>
                  <Link
                    to={`/incidents/${inc.id}`}
                    className="font-medium text-zinc-100 hover:text-teal-300 hover:underline"
                  >
                    {inc.title}
                  </Link>
                  <p className="text-xs text-zinc-400">{inc.failure_summary}</p>
                </div>
                <span className="text-xs uppercase text-zinc-400">{inc.status}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
