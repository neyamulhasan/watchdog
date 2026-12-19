import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { analyticsApi, monitorsApi } from "@/lib/api";
import type { AnalyticsWindow } from "@/types/api";

const WINDOWS: AnalyticsWindow[] = ["24h", "7d", "30d", "90d"];

function formatPct(val: number | null | undefined): string {
  return val != null ? `${val.toFixed(2)}%` : "—";
}

function formatMs(val: number | null | undefined): string {
  return val != null ? `${val.toFixed(1)} ms` : "—";
}

export function AnalyticsPage() {
  const [selectedId, setSelectedId] = useState<string>("");
  const [windowVal, setWindowVal] = useState<AnalyticsWindow>("24h");
  const [includeSimulated, setIncludeSimulated] = useState(true);

  const { data: monitorsData } = useQuery({
    queryKey: ["monitors"],
    queryFn: () => monitorsApi.list(),
  });
  const monitors = monitorsData?.items ?? [];
  const activeMonitorId = selectedId || monitors[0]?.id || "";

  const { data: stats, isLoading } = useQuery({
    queryKey: ["analytics", activeMonitorId, windowVal, includeSimulated],
    queryFn: () => analyticsApi.monitor(activeMonitorId, windowVal, includeSimulated),
    enabled: Boolean(activeMonitorId),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">Analytics</h1>
          <p className="text-sm text-zinc-400">
            Uptime SLIs, latency percentiles (P50/P95/P99), and incident recovery metrics.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-xs text-zinc-300">
            <input
              type="checkbox"
              checked={includeSimulated}
              onChange={(e) => setIncludeSimulated(e.target.checked)}
              className="rounded border-zinc-600 bg-[#0b0d10]"
            />
            Include simulated
          </label>

          <select
            aria-label="Select monitor"
            value={activeMonitorId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded border border-[#1e242d] bg-[#12161c] px-3 py-1.5 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
          >
            {monitors.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>

          <div className="flex gap-1 rounded border border-[#1e242d] bg-[#12161c] p-1">
            {WINDOWS.map((w) => (
              <button
                key={w}
                type="button"
                onClick={() => setWindowVal(w)}
                className={`rounded px-2.5 py-1 text-xs font-medium ${
                  windowVal === w ? "bg-teal-600 text-white" : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                {w}
              </button>
            ))}
          </div>
        </div>
      </div>

      {!activeMonitorId && (
        <div className="rounded-lg border border-[#1e242d] bg-[#12161c] p-6 text-sm text-zinc-400">
          Create a monitor first to inspect uptime and latency analytics.
        </div>
      )}

      {activeMonitorId && (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              { label: "24h Uptime", value: formatPct(stats?.uptime_24h) },
              { label: "7d Uptime", value: formatPct(stats?.uptime_7d) },
              { label: "30d Uptime", value: formatPct(stats?.uptime_30d) },
              { label: "90d Uptime", value: formatPct(stats?.uptime_90d) },
            ].map((item) => (
              <div key={item.label} className="rounded-lg border border-[#1e242d] bg-[#12161c] p-4">
                <p className="text-xs uppercase tracking-wider text-zinc-400">{item.label}</p>
                <p className="mt-2 text-2xl font-semibold text-emerald-400">
                  {isLoading ? "—" : item.value}
                </p>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              { label: "Avg Latency", value: formatMs(stats?.avg_latency_ms) },
              { label: "P50 Latency", value: formatMs(stats?.p50_latency_ms) },
              { label: "P95 Latency", value: formatMs(stats?.p95_latency_ms) },
              { label: "P99 Latency", value: formatMs(stats?.p99_latency_ms) },
            ].map((item) => (
              <div key={item.label} className="rounded-lg border border-[#1e242d] bg-[#12161c] p-4">
                <p className="text-xs uppercase tracking-wider text-zinc-400">{item.label}</p>
                <p className="mt-2 text-2xl font-semibold text-zinc-100">
                  {isLoading ? "—" : item.value}
                </p>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              { label: "Incidents", value: stats ? String(stats.incident_frequency) : "—" },
              {
                label: "MTTD",
                value: stats?.mttd_seconds != null ? `${stats.mttd_seconds}s` : "—",
              },
              {
                label: "MTTR",
                value: stats?.mttr_seconds != null ? `${stats.mttr_seconds}s` : "—",
              },
              {
                label: "Total Downtime",
                value: stats ? `${stats.total_downtime_seconds}s` : "—",
              },
            ].map((item) => (
              <div key={item.label} className="rounded-lg border border-[#1e242d] bg-[#12161c] p-4">
                <p className="text-xs uppercase tracking-wider text-zinc-400">{item.label}</p>
                <p className="mt-2 text-xl font-semibold text-zinc-200">{item.value}</p>
              </div>
            ))}
          </div>

          <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
            <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-zinc-300">
              Latency Trend ({windowVal})
            </h2>
            {!stats || stats.series.length === 0 ? (
              <p className="py-10 text-center text-sm text-zinc-400">
                No check telemetry recorded in this window yet.
              </p>
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={stats.series}>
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
                      name="Avg Latency (ms)"
                      stroke="#14b8a6"
                      fill="#14b8a6"
                      fillOpacity={0.15}
                    />
                    <Area
                      type="monotone"
                      dataKey="p95_latency_ms"
                      name="P95 Latency (ms)"
                      stroke="#f59e0b"
                      fill="#f59e0b"
                      fillOpacity={0.08}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
