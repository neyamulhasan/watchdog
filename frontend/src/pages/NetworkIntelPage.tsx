import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Globe, Lock, RefreshCw, ShieldAlert } from "lucide-react";
import { monitorsApi, networkIntelApi } from "@/lib/api";
import type { DiagnosticSeverity } from "@/types/api";

const FINDING_STYLES: Record<DiagnosticSeverity, string> = {
  critical: "border-red-500/40 bg-red-500/10 text-red-300",
  warning: "border-amber-500/40 bg-amber-500/10 text-amber-300",
  info: "border-teal-500/30 bg-teal-500/10 text-teal-200",
};

export function NetworkIntelPage() {
  const [selectedId, setSelectedId] = useState<string>("");
  const queryClient = useQueryClient();

  const { data: monitorsData } = useQuery({
    queryKey: ["monitors"],
    queryFn: () => monitorsApi.list(),
  });
  const monitors = monitorsData?.items ?? [];
  const activeMonitorId = selectedId || monitors[0]?.id || "";

  const { data: intel, isLoading } = useQuery({
    queryKey: ["network-intel", activeMonitorId],
    queryFn: () => networkIntelApi.get(activeMonitorId),
    enabled: Boolean(activeMonitorId),
  });

  const inspectMutation = useMutation({
    mutationFn: () => networkIntelApi.inspect(activeMonitorId),
    onSuccess: (updated) => {
      queryClient.setQueryData(["network-intel", activeMonitorId], updated);
      void queryClient.invalidateQueries({ queryKey: ["monitors"] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">
            Network Intelligence
          </h1>
          <p className="text-sm text-zinc-400">
            Deterministic DNS, TLS certificate, redirect chain, and connection timing diagnostics.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Select monitor"
            value={activeMonitorId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded border border-[#1e242d] bg-[#12161c] px-3 py-1.5 text-sm text-zinc-100"
          >
            {monitors.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={() => inspectMutation.mutate()}
            disabled={!activeMonitorId || inspectMutation.isPending}
            className="inline-flex items-center gap-2 rounded bg-teal-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-teal-500 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${inspectMutation.isPending ? "animate-spin" : ""}`} />
            {inspectMutation.isPending ? "Inspecting..." : "Run Live Inspection"}
          </button>
        </div>
      </div>

      {!activeMonitorId && (
        <div className="rounded-lg border border-[#1e242d] bg-[#12161c] p-6 text-sm text-zinc-400">
          Create a monitor to inspect DNS, TLS, and redirect diagnostics.
        </div>
      )}

      {activeMonitorId && !isLoading && intel && (
        <>
          <section className="space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
              Diagnostic Findings
            </h2>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {intel.findings.map((finding) => (
                <div
                  key={finding.code}
                  className={`rounded-lg border p-4 ${FINDING_STYLES[finding.severity]}`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-medium">{finding.title}</span>
                    <span className="font-mono text-[10px] uppercase">{finding.severity}</span>
                  </div>
                  <p className="mt-1 text-xs opacity-90">{finding.detail}</p>
                </div>
              ))}
            </div>
          </section>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
              <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-zinc-300">
                <Globe className="h-4 w-4 text-teal-400" />
                DNS &amp; Resolved IP
              </h2>
              <dl className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <dt className="text-zinc-400">Resolved IP</dt>
                  <dd className="font-mono text-zinc-100">{intel.resolved_ip ?? "—"}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-zinc-400">DNS Records</dt>
                  <dd className="font-mono text-xs text-zinc-300">
                    {intel.dns_records ? JSON.stringify(intel.dns_records) : "—"}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-zinc-400">HTTP Status</dt>
                  <dd className="font-mono text-zinc-100">{intel.http_status_code ?? "—"}</dd>
                </div>
              </dl>
            </section>

            <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
              <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-zinc-300">
                <Lock className="h-4 w-4 text-teal-400" />
                TLS Certificate
              </h2>
              <dl className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <dt className="text-zinc-400">Validity</dt>
                  <dd className="text-zinc-100">
                    {intel.tls_valid === true
                      ? "Valid"
                      : intel.tls_valid === false
                        ? "Invalid"
                        : "—"}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-zinc-400">Issuer</dt>
                  <dd className="truncate font-mono text-xs text-zinc-300">
                    {intel.tls_issuer ?? "—"}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-zinc-400">Days Remaining</dt>
                  <dd className="font-mono text-zinc-100">
                    {intel.tls_days_remaining != null ? `${intel.tls_days_remaining}d` : "—"}
                  </dd>
                </div>
              </dl>
            </section>
          </div>

          <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-zinc-300">
              <ShieldAlert className="h-4 w-4 text-teal-400" />
              Timing Waterfall &amp; Redirects ({intel.redirect_count} hop(s))
            </h2>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              {[
                { label: "DNS", val: intel.timing.dns_time_ms },
                { label: "TCP Connect", val: intel.timing.connect_time_ms },
                { label: "TLS", val: intel.timing.tls_time_ms },
                { label: "TTFB", val: intel.timing.ttfb_ms },
                { label: "Total", val: intel.timing.total_time_ms },
              ].map((t) => (
                <div key={t.label} className="rounded border border-[#1e242d] bg-[#0b0d10] p-3">
                  <p className="text-xs text-zinc-400">{t.label}</p>
                  <p className="mt-1 font-mono text-sm font-semibold text-zinc-100">
                    {t.val != null ? `${t.val} ms` : "—"}
                  </p>
                </div>
              ))}
            </div>
            {intel.redirect_chain.length > 0 && (
              <ul className="mt-4 space-y-1 border-t border-[#1e242d] pt-3 font-mono text-xs text-zinc-400">
                {intel.redirect_chain.map((hop, idx) => (
                  <li key={`${hop.url}-${idx}`}>
                    {hop.status_code} · {hop.url} ({hop.duration_ms} ms)
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </div>
  );
}
