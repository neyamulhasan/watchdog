import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2 } from "lucide-react";
import { Link } from "react-router-dom";
import { incidentsApi } from "@/lib/api";
import type { IncidentSeverity, IncidentStatus } from "@/types/api";

const STATUS_BADGE: Record<IncidentStatus, string> = {
  open: "border-red-500/30 bg-red-500/10 text-red-400",
  acknowledged: "border-amber-500/30 bg-amber-500/10 text-amber-400",
  resolved: "border-emerald-500/30 bg-emerald-500/10 text-emerald-400",
};

const SEVERITY_BADGE: Record<IncidentSeverity, string> = {
  critical: "bg-red-500/15 text-red-300",
  major: "bg-amber-500/15 text-amber-300",
  minor: "bg-zinc-700/60 text-zinc-300",
};

function formatDuration(seconds: number | null): string {
  if (seconds == null) return "Ongoing";
  if (seconds < 60) return `${seconds}s`;
  const mins = Math.floor(seconds / 60);
  const rem = seconds % 60;
  return `${mins}m ${rem}s`;
}

export function IncidentsPage() {
  const [statusFilter, setStatusFilter] = useState<string>("");
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["incidents", statusFilter],
    queryFn: () => incidentsApi.list(statusFilter ? { status: statusFilter } : undefined),
  });

  const ackMutation = useMutation({
    mutationFn: (id: string) => incidentsApi.acknowledge(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["incidents"] }),
  });

  const incidents = data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">Incidents</h1>
          <p className="text-sm text-zinc-400">
            Confirmed downtime events, timelines, acknowledgements, and recovery durations.
          </p>
        </div>

        <div className="flex gap-1.5 rounded-md border border-[#1e242d] bg-[#12161c] p-1">
          {[
            { label: "All", value: "" },
            { label: "Open", value: "open" },
            { label: "Acknowledged", value: "acknowledged" },
            { label: "Resolved", value: "resolved" },
          ].map((tab) => (
            <button
              key={tab.label}
              type="button"
              onClick={() => setStatusFilter(tab.value)}
              className={`rounded px-3 py-1 text-xs font-medium transition ${
                statusFilter === tab.value
                  ? "bg-teal-600 text-white"
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto rounded-lg border border-[#1e242d] bg-[#12161c]">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-[#1e242d] text-xs uppercase text-zinc-400">
            <tr>
              <th className="px-4 py-3">Incident</th>
              <th className="px-4 py-3">Severity</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Started (UTC)</th>
              <th className="px-4 py-3">Downtime</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1e242d]">
            {isLoading && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-zinc-400">
                  Loading incidents...
                </td>
              </tr>
            )}
            {!isLoading && incidents.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-zinc-400">
                  No incidents matching the current filter.
                </td>
              </tr>
            )}
            {incidents.map((inc) => (
              <tr key={inc.id} className="hover:bg-[#171c23]">
                <td className="px-4 py-3">
                  <Link
                    to={`/incidents/${inc.id}`}
                    className="font-medium text-zinc-100 hover:text-teal-300 hover:underline"
                  >
                    {inc.title}
                  </Link>
                  <p className="text-xs text-zinc-400">{inc.failure_summary}</p>
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`rounded px-2 py-0.5 text-xs font-medium uppercase ${SEVERITY_BADGE[inc.severity]}`}
                  >
                    {inc.severity}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${STATUS_BADGE[inc.status]}`}
                  >
                    {inc.status}
                  </span>
                </td>
                <td className="px-4 py-3 font-mono text-xs text-zinc-300">
                  {new Date(inc.started_at).toISOString().replace("T", " ").slice(0, 19)}
                </td>
                <td className="px-4 py-3 text-zinc-300">{formatDuration(inc.downtime_seconds)}</td>
                <td className="px-4 py-3 text-right">
                  {inc.status === "open" ? (
                    <button
                      type="button"
                      onClick={() => ackMutation.mutate(inc.id)}
                      disabled={ackMutation.isPending}
                      className="inline-flex items-center gap-1 rounded border border-amber-500/40 px-2.5 py-1 text-xs text-amber-300 hover:bg-amber-500/10"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Acknowledge
                    </button>
                  ) : (
                    <Link
                      to={`/incidents/${inc.id}`}
                      className="text-xs text-zinc-400 hover:text-zinc-200"
                    >
                      Timeline
                    </Link>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
