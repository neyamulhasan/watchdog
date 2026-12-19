import type { MonitorStatus } from "@/types/api";

const STATUS_STYLES: Record<MonitorStatus, { label: string; classes: string; dot: string }> = {
  operational: {
    label: "Operational",
    classes: "border-emerald-500/30 bg-emerald-500/10 text-emerald-400",
    dot: "bg-emerald-400",
  },
  degraded: {
    label: "Degraded",
    classes: "border-amber-500/30 bg-amber-500/10 text-amber-400",
    dot: "bg-amber-400",
  },
  down: {
    label: "Down",
    classes: "border-red-500/30 bg-red-500/10 text-red-400",
    dot: "bg-red-400",
  },
  paused: {
    label: "Paused",
    classes: "border-zinc-600/50 bg-zinc-800/70 text-zinc-400",
    dot: "bg-zinc-500",
  },
  unknown: {
    label: "Pending",
    classes: "border-sky-500/30 bg-sky-500/10 text-sky-300",
    dot: "bg-sky-400",
  },
};

export function StatusBadge({ status }: { status: MonitorStatus }) {
  const style = STATUS_STYLES[status];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${style.classes}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />
      {style.label}
    </span>
  );
}
