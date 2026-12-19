import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Check, Plus, Trash2 } from "lucide-react";
import { alertsApi, monitorsApi } from "@/lib/api";
import type { AlertChannel, AlertRuleType } from "@/types/api";

export function AlertsPage() {
  const queryClient = useQueryClient();
  const [monitorId, setMonitorId] = useState<string>("");
  const [ruleType, setRuleType] = useState<AlertRuleType>("monitor_down");
  const [channel, setChannel] = useState<AlertChannel>("in_app");
  const [email, setEmail] = useState("");
  const [threshold, setThreshold] = useState<string>("");

  const { data: monitorsData } = useQuery({
    queryKey: ["monitors"],
    queryFn: () => monitorsApi.list(),
  });
  const { data: rules = [] } = useQuery({
    queryKey: ["alert-rules"],
    queryFn: alertsApi.listRules,
  });
  const { data: notifsData } = useQuery({
    queryKey: ["notifications"],
    queryFn: alertsApi.listNotifications,
  });

  const createRule = useMutation({
    mutationFn: () =>
      alertsApi.createRule({
        monitor_id: monitorId || null,
        rule_type: ruleType,
        channel,
        target_config: channel === "email" && email.trim() ? { email: email.trim() } : {},
        threshold_value: threshold ? Number.parseInt(threshold, 10) : null,
      }),
    onSuccess: async () => {
      setThreshold("");
      setEmail("");
      await queryClient.invalidateQueries({ queryKey: ["alert-rules"] });
    },
  });

  const toggleRule = useMutation({
    mutationFn: ({ id, enabled }: { id: string; enabled: boolean }) =>
      alertsApi.updateRule(id, { is_enabled: enabled }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["alert-rules"] }),
  });

  const deleteRule = useMutation({
    mutationFn: (id: string) => alertsApi.deleteRule(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["alert-rules"] }),
  });

  const ackNotif = useMutation({
    mutationFn: (id: string) => alertsApi.acknowledgeNotification(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    createRule.mutate();
  };

  const monitors = monitorsData?.items ?? [];
  const notifications = notifsData?.items ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">Alert Center</h1>
        <p className="text-sm text-zinc-400">
          Configure down, recovery, latency, and TLS expiration rules and review notifications.
        </p>
      </div>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-zinc-300">
          Create Alert Rule
        </h2>
        <form onSubmit={handleCreate} className="grid grid-cols-1 gap-3 md:grid-cols-5">
          <select
            aria-label="Monitor scope"
            value={monitorId}
            onChange={(e) => setMonitorId(e.target.value)}
            className="rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100"
          >
            <option value="">All Monitors</option>
            {monitors.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Rule condition"
            value={ruleType}
            onChange={(e) => setRuleType(e.target.value as AlertRuleType)}
            className="rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100"
          >
            <option value="monitor_down">Monitor Down</option>
            <option value="monitor_recovered">Monitor Recovered</option>
            <option value="latency_threshold">Latency Threshold (ms)</option>
            <option value="tls_expiring">TLS Expiring (days)</option>
          </select>

          <select
            aria-label="Delivery channel"
            value={channel}
            onChange={(e) => setChannel(e.target.value as AlertChannel)}
            className="rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100"
          >
            <option value="in_app">In-App</option>
            <option value="email">Email (SMTP)</option>
          </select>

          {channel === "email" ? (
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="oncall@example.com"
              className="rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100"
            />
          ) : (
            <input
              type="number"
              min={1}
              value={threshold}
              onChange={(e) => setThreshold(e.target.value)}
              placeholder={
                ruleType === "latency_threshold"
                  ? "Latency ms (e.g. 1000)"
                  : ruleType === "tls_expiring"
                    ? "Days (e.g. 14)"
                    : "Threshold (optional)"
              }
              className="rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100"
            />
          )}

          <button
            type="submit"
            disabled={createRule.isPending}
            className="inline-flex items-center justify-center gap-1.5 rounded bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-500"
          >
            <Plus className="h-4 w-4" />
            Add Rule
          </button>
        </form>
      </section>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-zinc-300">
          Configured Rules ({rules.length})
        </h2>
        <div className="divide-y divide-[#1e242d]">
          {rules.length === 0 && <p className="text-sm text-zinc-400">No alert rules yet.</p>}
          {rules.map((r) => (
            <div
              key={r.id}
              className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
            >
              <div>
                <span className="font-medium text-zinc-100">{r.rule_type}</span>
                <span className="ml-2 rounded bg-zinc-800 px-2 py-0.5 text-xs text-zinc-300">
                  {r.channel}
                </span>
                {r.threshold_value != null && (
                  <span className="ml-2 text-xs text-zinc-400">threshold: {r.threshold_value}</span>
                )}
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => toggleRule.mutate({ id: r.id, enabled: !r.is_enabled })}
                  className={`rounded border px-2.5 py-1 text-xs ${
                    r.is_enabled
                      ? "border-emerald-500/40 text-emerald-400"
                      : "border-zinc-600 text-zinc-400"
                  }`}
                >
                  {r.is_enabled ? "Enabled" : "Disabled"}
                </button>
                <button
                  type="button"
                  onClick={() => deleteRule.mutate(r.id)}
                  aria-label="Delete rule"
                  className="rounded border border-red-500/30 p-1.5 text-red-400 hover:bg-red-500/10"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-zinc-300">
          <Bell className="h-4 w-4 text-teal-400" />
          Notification History
        </h2>
        <div className="divide-y divide-[#1e242d]">
          {notifications.length === 0 && (
            <p className="text-sm text-zinc-400">No notifications sent yet.</p>
          )}
          {notifications.map((n) => (
            <div
              key={n.id}
              className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
            >
              <div>
                <p className="font-medium text-zinc-100">{n.title}</p>
                <p className="text-xs text-zinc-400">
                  {n.message} · {n.channel} ({n.delivery_status})
                </p>
              </div>
              {n.acknowledged_at ? (
                <span className="text-xs text-emerald-400">Acknowledged</span>
              ) : (
                <button
                  type="button"
                  onClick={() => ackNotif.mutate(n.id)}
                  className="inline-flex items-center gap-1 rounded border border-[#262d38] px-2.5 py-1 text-xs text-zinc-300 hover:bg-zinc-800"
                >
                  <Check className="h-3.5 w-3.5" />
                  Acknowledge
                </button>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
