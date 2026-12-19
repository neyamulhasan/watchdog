import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Wrench } from "lucide-react";
import { useParams } from "react-router-dom";
import { StatusBadge } from "@/components/StatusBadge";
import { statusPagesApi } from "@/lib/api";
import type { MonitorStatus } from "@/types/api";

export function PublicStatusPage() {
  const { slug = "" } = useParams();

  const {
    data: page,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ["public-status", slug],
    queryFn: () => statusPagesApi.getPublic(slug),
    enabled: Boolean(slug),
  });

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#0b0d10] text-sm text-zinc-400">
        Loading status page...
      </div>
    );
  }

  if (isError || !page) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#0b0d10] text-sm text-red-400">
        Status page not found or private.
      </div>
    );
  }

  const isHealthy = page.overall_status === "operational";

  return (
    <div className="min-h-screen bg-[#0b0d10] px-4 py-10 text-zinc-100">
      <div className="mx-auto max-w-3xl space-y-6">
        <header className="flex items-center justify-between border-b border-[#1e242d] pb-5">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">{page.title}</h1>
            {page.description && <p className="mt-1 text-sm text-zinc-400">{page.description}</p>}
          </div>
          <img src="/logo.png" alt="WatchDog" className="h-8 w-auto object-contain" />
        </header>

        <div
          className={`flex items-center gap-3 rounded-lg border p-4 ${
            isHealthy
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
              : "border-amber-500/30 bg-amber-500/10 text-amber-300"
          }`}
        >
          {isHealthy ? <CheckCircle2 className="h-5 w-5" /> : <AlertTriangle className="h-5 w-5" />}
          <span className="font-medium capitalize">{page.overall_status.replace("_", " ")}</span>
        </div>

        {page.maintenance_announcements.length > 0 && (
          <section className="space-y-2">
            {page.maintenance_announcements.map((m, idx) => (
              <div
                key={`${m.title}-${idx}`}
                className="flex items-start gap-3 rounded-lg border border-sky-500/30 bg-sky-500/10 p-4 text-sm text-sky-200"
              >
                <Wrench className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <p className="font-medium">{m.title}</p>
                  <p className="text-xs opacity-90">{m.message}</p>
                </div>
              </div>
            ))}
          </section>
        )}

        <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-zinc-300">
            Services
          </h2>
          <div className="divide-y divide-[#1e242d]">
            {page.services.length === 0 && (
              <p className="text-sm text-zinc-400">No services attached.</p>
            )}
            {page.services.map((svc, idx) => (
              <div
                key={`${svc.name}-${idx}`}
                className="flex flex-wrap items-center justify-between gap-3 py-3"
              >
                <div>
                  <p className="font-medium text-zinc-100">{svc.name}</p>
                  <p className="text-xs text-zinc-400">
                    {svc.group_name}
                    {svc.uptime_30d != null ? ` · ${svc.uptime_30d.toFixed(2)}% (30d)` : ""}
                  </p>
                </div>
                <StatusBadge status={svc.status as MonitorStatus} />
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-zinc-300">
            Recent Incidents
          </h2>
          {page.recent_incidents.length === 0 ? (
            <p className="text-sm text-zinc-400">No recent incidents reported.</p>
          ) : (
            <div className="divide-y divide-[#1e242d]">
              {page.recent_incidents.map((inc, idx) => (
                <div key={`${inc.title}-${idx}`} className="py-2.5 text-sm">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-zinc-100">{inc.title}</span>
                    <span className="text-xs uppercase text-zinc-400">{inc.status}</span>
                  </div>
                  <p className="text-xs text-zinc-400">
                    Started: {new Date(inc.started_at).toISOString().replace("T", " ").slice(0, 19)}
                  </p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
