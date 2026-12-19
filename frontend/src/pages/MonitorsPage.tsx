import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pause, Play, Plus, Search, Trash2, Zap } from "lucide-react";
import { Link } from "react-router-dom";
import { MonitorModal } from "@/components/MonitorModal";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, monitorsApi } from "@/lib/api";
import type { Monitor, MonitorCreateInput } from "@/types/api";

export function MonitorsPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Monitor | null>(null);
  const [modalError, setModalError] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["monitors", search],
    queryFn: () => monitorsApi.list(search ? { search } : undefined),
  });

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["monitors"] });

  const createMutation = useMutation({
    mutationFn: (input: MonitorCreateInput) => monitorsApi.create(input),
    onSuccess: async () => {
      await invalidate();
      setModalOpen(false);
    },
    onError: (err) => setModalError(err instanceof ApiError ? err.message : "Failed to save."),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, input }: { id: string; input: MonitorCreateInput }) =>
      monitorsApi.update(id, input),
    onSuccess: async () => {
      await invalidate();
      setModalOpen(false);
      setEditing(null);
    },
    onError: (err) => setModalError(err instanceof ApiError ? err.message : "Failed to update."),
  });

  const toggleMutation = useMutation({
    mutationFn: (m: Monitor) => (m.is_active ? monitorsApi.pause(m.id) : monitorsApi.resume(m.id)),
    onSuccess: invalidate,
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => monitorsApi.remove(id),
    onSuccess: invalidate,
  });

  const triggerMutation = useMutation({
    mutationFn: (id: string) => monitorsApi.trigger(id),
    onSuccess: invalidate,
  });

  const monitors = data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">Monitors</h1>
          <p className="text-sm text-zinc-400">
            Manage HTTP/HTTPS endpoints, check intervals, and validation thresholds.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setEditing(null);
            setModalError(null);
            setModalOpen(true);
          }}
          className="inline-flex items-center gap-2 rounded-md bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-500"
        >
          <Plus className="h-4 w-4" />
          New Monitor
        </button>
      </div>

      <div className="relative max-w-sm">
        <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-zinc-500" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter by name or URL..."
          className="w-full rounded-md border border-[#1e242d] bg-[#12161c] py-2 pr-3 pl-9 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
        />
      </div>

      <div className="overflow-x-auto rounded-lg border border-[#1e242d] bg-[#12161c]">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-[#1e242d] text-xs uppercase text-zinc-400">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Endpoint</th>
              <th className="px-4 py-3">Interval</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1e242d]">
            {isLoading && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-zinc-400">
                  Loading monitors...
                </td>
              </tr>
            )}
            {!isLoading && monitors.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-zinc-400">
                  No monitors found.
                </td>
              </tr>
            )}
            {monitors.map((m) => (
              <tr key={m.id} className="hover:bg-[#171c23]">
                <td className="px-4 py-3 font-medium text-zinc-100">
                  <div className="flex items-center gap-2">
                    <Link to={`/monitors/${m.id}`} className="hover:text-teal-300 hover:underline">
                      {m.name}
                    </Link>
                    {m.is_simulated && (
                      <span className="rounded bg-sky-500/15 px-1.5 py-0.5 text-[10px] text-sky-300">
                        SIMULATED
                      </span>
                    )}
                  </div>
                </td>
                <td className="px-4 py-3 font-mono text-xs text-zinc-400">
                  {m.http_method} {m.url}
                </td>
                <td className="px-4 py-3 text-zinc-300">{m.interval_seconds}s</td>
                <td className="px-4 py-3">
                  <StatusBadge status={m.current_status} />
                </td>
                <td className="px-4 py-3 text-right">
                  <div className="inline-flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => triggerMutation.mutate(m.id)}
                      disabled={triggerMutation.isPending}
                      aria-label="Run check now"
                      title="Run check now"
                      className="rounded border border-teal-500/30 p-1.5 text-teal-400 hover:bg-teal-500/10 disabled:opacity-50"
                    >
                      <Zap className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setEditing(m);
                        setModalError(null);
                        setModalOpen(true);
                      }}
                      className="rounded border border-[#262d38] px-2.5 py-1 text-xs text-zinc-300 hover:bg-zinc-800"
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => toggleMutation.mutate(m)}
                      aria-label={m.is_active ? "Pause monitor" : "Resume monitor"}
                      className="rounded border border-[#262d38] p-1.5 text-zinc-300 hover:bg-zinc-800"
                    >
                      {m.is_active ? (
                        <Pause className="h-3.5 w-3.5" />
                      ) : (
                        <Play className="h-3.5 w-3.5" />
                      )}
                    </button>
                    <button
                      type="button"
                      onClick={() => deleteMutation.mutate(m.id)}
                      aria-label="Delete monitor"
                      className="rounded border border-red-500/30 p-1.5 text-red-400 hover:bg-red-500/10"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {modalOpen && (
        <MonitorModal
          initial={editing}
          isSubmitting={createMutation.isPending || updateMutation.isPending}
          errorMessage={modalError}
          onClose={() => {
            setModalOpen(false);
            setEditing(null);
          }}
          onSubmit={async (payload) => {
            setModalError(null);
            if (editing) {
              await updateMutation.mutateAsync({ id: editing.id, input: payload });
            } else {
              await createMutation.mutateAsync(payload);
            }
          }}
        />
      )}
    </div>
  );
}
