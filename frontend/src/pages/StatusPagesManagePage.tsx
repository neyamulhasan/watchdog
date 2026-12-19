import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Plus, Radio, Trash2 } from "lucide-react";
import { Link } from "react-router-dom";
import { ApiError, monitorsApi, statusPagesApi } from "@/lib/api";

export function StatusPagesManagePage() {
  const queryClient = useQueryClient();
  const [slug, setSlug] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [maintenanceTitle, setMaintenanceTitle] = useState("");
  const [selectedMonitorIds, setSelectedMonitorIds] = useState<string[]>([]);
  const [isPublic, setIsPublic] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: pages = [] } = useQuery({
    queryKey: ["status-pages"],
    queryFn: statusPagesApi.list,
  });
  const { data: monitorsData } = useQuery({
    queryKey: ["monitors"],
    queryFn: () => monitorsApi.list(),
  });

  const createPage = useMutation({
    mutationFn: () =>
      statusPagesApi.create({
        slug: slug.trim().toLowerCase(),
        title: title.trim(),
        description: description.trim() || null,
        is_public: isPublic,
        monitors: selectedMonitorIds.map((monitor_id, idx) => ({
          monitor_id,
          group_name: "Core Services",
          display_name: null,
          display_order: idx,
        })),
        maintenance_announcements: maintenanceTitle.trim()
          ? [
              {
                title: maintenanceTitle.trim(),
                message: "Scheduled maintenance window in effect.",
                status: "scheduled",
              },
            ]
          : [],
      }),
    onSuccess: async () => {
      setSlug("");
      setTitle("");
      setDescription("");
      setMaintenanceTitle("");
      setSelectedMonitorIds([]);
      setErrorMsg(null);
      await queryClient.invalidateQueries({ queryKey: ["status-pages"] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiError ? err.message : "Failed to create page."),
  });

  const togglePublish = useMutation({
    mutationFn: ({ id, next }: { id: string; next: boolean }) =>
      statusPagesApi.update(id, { is_public: next }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["status-pages"] }),
  });

  const deletePage = useMutation({
    mutationFn: (id: string) => statusPagesApi.remove(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["status-pages"] }),
  });

  const monitors = monitorsData?.items ?? [];

  const toggleMonitor = (id: string) => {
    setSelectedMonitorIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createPage.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-zinc-100">
          <Radio className="h-6 w-6 text-teal-400" />
          Public Status Pages
        </h1>
        <p className="text-sm text-zinc-400">
          Publish sanitized status pages with grouped monitors, uptime history, and maintenance
          notices.
        </p>
      </div>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-zinc-300">
          Create Status Page
        </h2>
        {errorMsg && (
          <div className="mb-3 rounded border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300">
            {errorMsg}
          </div>
        )}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <input
              required
              value={slug}
              onChange={(e) => setSlug(e.target.value)}
              placeholder="slug (e.g. acme-api)"
              className="rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100"
            />
            <input
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Page Title"
              className="rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100"
            />
            <input
              value={maintenanceTitle}
              onChange={(e) => setMaintenanceTitle(e.target.value)}
              placeholder="Maintenance notice (optional)"
              className="rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100"
            />
          </div>

          <input
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Short public description (optional)"
            className="w-full rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100"
          />

          {monitors.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-medium text-zinc-400">Include Monitors:</p>
              <div className="flex flex-wrap gap-3">
                {monitors.map((m) => (
                  <label key={m.id} className="flex items-center gap-2 text-xs text-zinc-300">
                    <input
                      type="checkbox"
                      checked={selectedMonitorIds.includes(m.id)}
                      onChange={() => toggleMonitor(m.id)}
                    />
                    {m.name}
                  </label>
                ))}
              </div>
            </div>
          )}

          <div className="flex items-center justify-between">
            <label className="flex items-center gap-2 text-xs text-zinc-300">
              <input
                type="checkbox"
                checked={isPublic}
                onChange={(e) => setIsPublic(e.target.checked)}
              />
              Publish publicly immediately
            </label>
            <button
              type="submit"
              disabled={createPage.isPending}
              className="inline-flex items-center gap-2 rounded bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-500"
            >
              <Plus className="h-4 w-4" />
              Create Status Page
            </button>
          </div>
        </form>
      </section>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-zinc-300">
          Your Status Pages ({pages.length})
        </h2>
        <div className="divide-y divide-[#1e242d]">
          {pages.length === 0 && <p className="text-sm text-zinc-400">No status pages yet.</p>}
          {pages.map((p) => (
            <div
              key={p.id}
              className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
            >
              <div>
                <p className="font-medium text-zinc-100">{p.title}</p>
                <p className="font-mono text-xs text-zinc-400">
                  /status/{p.slug} · {p.monitors.length} service(s)
                </p>
              </div>
              <div className="flex items-center gap-2">
                {p.is_public && (
                  <Link
                    to={`/status/${p.slug}`}
                    className="inline-flex items-center gap-1 rounded border border-teal-500/30 px-2.5 py-1 text-xs text-teal-300 hover:bg-teal-500/10"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    Open Public Page
                  </Link>
                )}
                <button
                  type="button"
                  onClick={() => togglePublish.mutate({ id: p.id, next: !p.is_public })}
                  className="rounded border border-[#262d38] px-2.5 py-1 text-xs text-zinc-300 hover:bg-zinc-800"
                >
                  {p.is_public ? "Published" : "Private"}
                </button>
                <button
                  type="button"
                  onClick={() => deletePage.mutate(p.id)}
                  aria-label="Delete status page"
                  className="rounded border border-red-500/30 p-1.5 text-red-400 hover:bg-red-500/10"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
