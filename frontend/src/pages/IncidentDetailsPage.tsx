import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, MessageSquarePlus, ShieldCheck } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { ApiError, incidentsApi } from "@/lib/api";

export function IncidentDetailsPage() {
  const { incidentId = "" } = useParams();
  const queryClient = useQueryClient();
  const [note, setNote] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);

  const { data: incident, isLoading } = useQuery({
    queryKey: ["incident", incidentId],
    queryFn: () => incidentsApi.get(incidentId),
    enabled: Boolean(incidentId),
  });

  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: ["incident", incidentId] });
    await queryClient.invalidateQueries({ queryKey: ["incidents"] });
  };

  const ackMutation = useMutation({
    mutationFn: () => incidentsApi.acknowledge(incidentId),
    onSuccess: refresh,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Action failed."),
  });

  const resolveMutation = useMutation({
    mutationFn: () => incidentsApi.resolve(incidentId),
    onSuccess: refresh,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Action failed."),
  });

  const noteMutation = useMutation({
    mutationFn: (msg: string) => incidentsApi.addNote(incidentId, msg),
    onSuccess: async () => {
      setNote("");
      await refresh();
    },
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Failed to add note."),
  });

  const handleNoteSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!note.trim()) return;
    setActionError(null);
    noteMutation.mutate(note.trim());
  };

  if (isLoading) {
    return <p className="text-sm text-zinc-400">Loading incident timeline...</p>;
  }

  if (!incident) {
    return (
      <div className="space-y-3">
        <p className="text-sm text-red-400">Incident not found.</p>
        <Link to="/incidents" className="text-sm text-teal-400 hover:underline">
          Back to Incidents
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-4xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <Link
            to="/incidents"
            className="inline-flex items-center gap-1.5 text-xs text-zinc-400 hover:text-zinc-200"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Incidents
          </Link>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">{incident.title}</h1>
          <p className="text-sm text-zinc-400">{incident.failure_summary}</p>
        </div>

        <div className="flex gap-2">
          {incident.status === "open" && (
            <button
              type="button"
              onClick={() => ackMutation.mutate()}
              disabled={ackMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs font-medium text-amber-300 hover:bg-amber-500/20"
            >
              <CheckCircle2 className="h-4 w-4" />
              Acknowledge
            </button>
          )}
          {incident.status !== "resolved" && (
            <button
              type="button"
              onClick={() => resolveMutation.mutate()}
              disabled={resolveMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded bg-emerald-600 px-3 py-2 text-xs font-medium text-white hover:bg-emerald-500"
            >
              <ShieldCheck className="h-4 w-4" />
              Resolve
            </button>
          )}
        </div>
      </div>

      {actionError && (
        <div className="rounded border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300">
          {actionError}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-[#1e242d] bg-[#12161c] p-4">
          <p className="text-xs uppercase text-zinc-400">Status</p>
          <p className="mt-1 text-lg font-semibold capitalize text-zinc-100">{incident.status}</p>
        </div>
        <div className="rounded-lg border border-[#1e242d] bg-[#12161c] p-4">
          <p className="text-xs uppercase text-zinc-400">Severity</p>
          <p className="mt-1 text-lg font-semibold uppercase text-zinc-100">{incident.severity}</p>
        </div>
        <div className="rounded-lg border border-[#1e242d] bg-[#12161c] p-4">
          <p className="text-xs uppercase text-zinc-400">Downtime</p>
          <p className="mt-1 text-lg font-semibold text-zinc-100">
            {incident.downtime_seconds != null ? `${incident.downtime_seconds}s` : "Ongoing"}
          </p>
        </div>
      </div>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-zinc-300">
          Incident Timeline
        </h2>

        <div className="space-y-4">
          {incident.events.map((ev) => (
            <div key={ev.id} className="border-l-2 border-teal-500/40 pl-4">
              <div className="flex items-center gap-2 text-xs text-zinc-400">
                <span className="font-mono uppercase text-teal-300">{ev.event_type}</span>
                <span>·</span>
                <span>{new Date(ev.created_at).toISOString().replace("T", " ").slice(0, 19)}</span>
              </div>
              <p className="mt-1 text-sm text-zinc-200">{ev.message}</p>
            </div>
          ))}
        </div>

        <form
          onSubmit={handleNoteSubmit}
          className="mt-6 flex gap-2 border-t border-[#1e242d] pt-4"
        >
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Add investigation note..."
            className="flex-1 rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={noteMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded bg-zinc-100 px-4 py-2 text-sm font-semibold text-zinc-900 hover:bg-white"
          >
            <MessageSquarePlus className="h-4 w-4" />
            Add Note
          </button>
        </form>
      </section>
    </div>
  );
}
