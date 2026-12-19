import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Play } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, monitorsApi } from "@/lib/api";

export function MonitorDetailsPage() {
  const { monitorId = "" } = useParams();
  const queryClient = useQueryClient();

  const { data: monitor, isLoading: loadingMonitor } = useQuery({
    queryKey: ["monitor", monitorId],
    queryFn: () => monitorsApi.get(monitorId),
    enabled: Boolean(monitorId),
  });

  const { data: checksData, isLoading: loadingChecks } = useQuery({
    queryKey: ["monitor-checks", monitorId],
    queryFn: () => monitorsApi.checks(monitorId, 25),
    enabled: Boolean(monitorId),
  });

  const triggerMutation = useMutation({
    mutationFn: () => monitorsApi.trigger(monitorId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["monitor", monitorId] });
      await queryClient.invalidateQueries({ queryKey: ["monitor-checks", monitorId] });
      await queryClient.invalidateQueries({ queryKey: ["monitors"] });
    },
  });

  if (loadingMonitor) {
    return <p className="text-sm text-zinc-400">Loading monitor details...</p>;
  }

  if (!monitor) {
    return (
      <div className="space-y-3">
        <p className="text-sm text-red-400">Monitor not found.</p>
        <Link to="/monitors" className="text-sm text-teal-400 hover:underline">
          Back to Monitors
        </Link>
      </div>
    );
  }

  const checks = checksData?.items ?? [];
  const latest = checks[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <Link
            to="/monitors"
            className="inline-flex items-center gap-1.5 text-xs text-zinc-400 hover:text-zinc-200"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Monitors
          </Link>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">{monitor.name}</h1>
            <StatusBadge status={monitor.current_status} />
            {monitor.is_simulated && (
              <span className="rounded border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 text-xs text-sky-300">
                SIMULATED
              </span>
            )}
          </div>
          <p className="font-mono text-xs text-zinc-400">
            {monitor.http_method} {monitor.url} · every {monitor.interval_seconds}s
          </p>
        </div>

        <button
          type="button"
          onClick={() => triggerMutation.mutate()}
          disabled={triggerMutation.isPending}
          className="inline-flex items-center gap-2 rounded-md bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-500 disabled:opacity-50"
        >
          <Play className="h-4 w-4" />
          {triggerMutation.isPending ? "Running Check..." : "Run Check Now"}
        </button>
      </div>

      {triggerMutation.isError && (
        <div className="rounded border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300">
          {triggerMutation.error instanceof ApiError
            ? triggerMutation.error.message
            : "Failed to trigger check."}
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
        {[
          { label: "DNS", val: latest?.dns_time_ms != null ? `${latest.dns_time_ms} ms` : "—" },
          {
            label: "TCP Connect",
            val: latest?.connect_time_ms != null ? `${latest.connect_time_ms} ms` : "—",
          },
          { label: "TLS", val: latest?.tls_time_ms != null ? `${latest.tls_time_ms} ms` : "—" },
          { label: "TTFB", val: latest?.ttfb_ms != null ? `${latest.ttfb_ms} ms` : "—" },
          { label: "Total", val: latest ? `${latest.total_time_ms} ms` : "—" },
        ].map((metric) => (
          <div key={metric.label} className="rounded-lg border border-[#1e242d] bg-[#12161c] p-4">
            <p className="text-xs uppercase tracking-wider text-zinc-400">{metric.label}</p>
            <p className="mt-1.5 text-xl font-semibold text-zinc-100">{metric.val}</p>
          </div>
        ))}
      </div>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
            Recent Check History
          </h2>
          {latest?.resolved_ip && (
            <span className="font-mono text-xs text-zinc-400">
              Resolved IP: {latest.resolved_ip}
              {latest.tls_issuer ? ` · TLS: ${latest.tls_issuer}` : ""}
            </span>
          )}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-[#1e242d] text-xs uppercase text-zinc-400">
              <tr>
                <th className="py-2 pr-4">Checked At (UTC)</th>
                <th className="py-2 pr-4">Result</th>
                <th className="py-2 pr-4">HTTP</th>
                <th className="py-2 pr-4">Total</th>
                <th className="py-2 pr-4">Size</th>
                <th className="py-2">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e242d]">
              {loadingChecks && (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-zinc-400">
                    Loading checks...
                  </td>
                </tr>
              )}
              {!loadingChecks && checks.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-zinc-400">
                    No checks recorded yet. Click &ldquo;Run Check Now&rdquo; to execute a probe.
                  </td>
                </tr>
              )}
              {checks.map((c) => (
                <tr key={c.id}>
                  <td className="py-2.5 pr-4 font-mono text-xs text-zinc-300">
                    {new Date(c.checked_at).toISOString().replace("T", " ").slice(0, 19)}
                  </td>
                  <td className="py-2.5 pr-4">
                    <span
                      className={`rounded px-2 py-0.5 text-xs font-medium ${
                        c.status === "up"
                          ? "bg-emerald-500/15 text-emerald-400"
                          : c.status === "degraded"
                            ? "bg-amber-500/15 text-amber-400"
                            : "bg-red-500/15 text-red-400"
                      }`}
                    >
                      {c.status.toUpperCase()}
                    </span>
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-xs text-zinc-300">
                    {c.http_status_code ?? "—"}
                  </td>
                  <td className="py-2.5 pr-4 text-zinc-300">{c.total_time_ms} ms</td>
                  <td className="py-2.5 pr-4 text-zinc-400">
                    {c.response_size_bytes != null ? `${c.response_size_bytes} B` : "—"}
                  </td>
                  <td className="py-2.5 text-xs text-zinc-400">
                    {c.error_message ??
                      (c.redirect_count > 0 ? `${c.redirect_count} redirect(s)` : "OK")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
