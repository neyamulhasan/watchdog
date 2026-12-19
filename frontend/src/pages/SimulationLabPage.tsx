import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, Play } from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, monitorsApi, simulationApi } from "@/lib/api";
import type { SimulationScenario } from "@/types/api";

const SCENARIOS: Array<{ value: SimulationScenario; label: string }> = [
  { value: "http_200", label: "HTTP 200 (Healthy)" },
  { value: "http_404", label: "HTTP 404 (Not Found)" },
  { value: "http_500", label: "HTTP 500 (Server Error)" },
  { value: "http_503", label: "HTTP 503 (Unavailable)" },
  { value: "slow", label: "Slow Response (1450 ms)" },
  { value: "timeout", label: "Request Timeout" },
  { value: "outage", label: "Temporary Outage" },
  { value: "recovery", label: "Recovery (200 OK)" },
];

export function SimulationLabPage() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("Simulated Gateway");
  const [scenario, setScenario] = useState<SimulationScenario>("http_200");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data } = useQuery({
    queryKey: ["monitors", "simulated"],
    queryFn: () => monitorsApi.list(),
  });

  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: ["monitors"] });
    await queryClient.invalidateQueries({ queryKey: ["incidents"] });
  };

  const createSim = useMutation({
    mutationFn: () => simulationApi.createMonitor({ name, scenario }),
    onSuccess: async () => {
      setErrorMsg(null);
      await refresh();
    },
    onError: (err) => setErrorMsg(err instanceof ApiError ? err.message : "Failed to simulate."),
  });

  const switchMutation = useMutation({
    mutationFn: ({ id, next }: { id: string; next: SimulationScenario }) =>
      simulationApi.switchScenario(id, next),
    onSuccess: refresh,
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createSim.mutate();
  };

  const simMonitors = (data?.items ?? []).filter((m) => m.is_simulated);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-zinc-100">
          <FlaskConical className="h-6 w-6 text-teal-400" />
          Simulation Lab
        </h1>
        <p className="text-sm text-zinc-400">
          Safely demonstrate outages, slow responses, timeouts, and incident recovery without
          touching external websites. Simulated results are isolated from production analytics.
        </p>
      </div>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-zinc-300">
          Launch Simulated Monitor
        </h2>
        {errorMsg && (
          <div className="mb-3 rounded border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300">
            {errorMsg}
          </div>
        )}
        <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            placeholder="Simulated Service Name"
            className="rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 md:col-span-2"
          />
          <select
            aria-label="Simulation scenario"
            value={scenario}
            onChange={(e) => setScenario(e.target.value as SimulationScenario)}
            className="rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100"
          >
            {SCENARIOS.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={createSim.isPending}
            className="inline-flex items-center justify-center gap-2 rounded bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-500"
          >
            <Play className="h-4 w-4" />
            Launch &amp; Probe
          </button>
        </form>
      </section>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-zinc-300">
          Active Simulated Monitors ({simMonitors.length})
        </h2>
        <div className="space-y-3">
          {simMonitors.length === 0 && (
            <p className="text-sm text-zinc-400">No simulated monitors yet.</p>
          )}
          {simMonitors.map((m) => (
            <div
              key={m.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded border border-[#1e242d] bg-[#0b0d10] p-4"
            >
              <div>
                <div className="flex items-center gap-2">
                  <Link
                    to={`/monitors/${m.id}`}
                    className="font-medium text-zinc-100 hover:text-teal-300 hover:underline"
                  >
                    {m.name}
                  </Link>
                  <span className="rounded bg-sky-500/15 px-1.5 py-0.5 text-[10px] text-sky-300">
                    SIMULATED · {m.simulation_scenario}
                  </span>
                  <StatusBadge status={m.current_status} />
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(["http_200", "slow", "http_500", "timeout", "outage", "recovery"] as const).map(
                  (next) => (
                    <button
                      key={next}
                      type="button"
                      onClick={() => switchMutation.mutate({ id: m.id, next })}
                      className="rounded border border-[#262d38] px-2.5 py-1 font-mono text-xs text-zinc-300 hover:border-teal-500 hover:text-teal-300"
                    >
                      {next}
                    </button>
                  ),
                )}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
