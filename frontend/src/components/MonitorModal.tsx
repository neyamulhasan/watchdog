import { useState, type FormEvent } from "react";
import { X } from "lucide-react";
import type { HTTPMethod, Monitor, MonitorCreateInput } from "@/types/api";

interface MonitorModalProps {
  initial?: Monitor | null;
  isSubmitting: boolean;
  errorMessage: string | null;
  onClose: () => void;
  onSubmit: (payload: MonitorCreateInput) => Promise<void>;
}

const METHODS: HTTPMethod[] = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"];

export function MonitorModal({
  initial,
  isSubmitting,
  errorMessage,
  onClose,
  onSubmit,
}: MonitorModalProps) {
  const [name, setName] = useState(initial?.name ?? "");
  const [url, setUrl] = useState(initial?.url ?? "");
  const [httpMethod, setHttpMethod] = useState<HTTPMethod>(initial?.http_method ?? "GET");
  const [intervalSeconds, setIntervalSeconds] = useState(initial?.interval_seconds ?? 60);
  const [timeoutMs, setTimeoutMs] = useState(initial?.timeout_ms ?? 10000);
  const [statusCodesText, setStatusCodesText] = useState(
    (initial?.expected_status_codes ?? [200]).join(", "),
  );

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const expected_status_codes = statusCodesText
      .split(",")
      .map((part) => Number.parseInt(part.trim(), 10))
      .filter((code) => !Number.isNaN(code) && code >= 100 && code <= 599);

    await onSubmit({
      name,
      url,
      http_method: httpMethod,
      interval_seconds: intervalSeconds,
      timeout_ms: timeoutMs,
      expected_status_codes: expected_status_codes.length > 0 ? expected_status_codes : [200],
    });
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="monitor-modal-title"
    >
      <div className="w-full max-w-lg rounded-lg border border-[#1e242d] bg-[#12161c] p-6 shadow-2xl">
        <div className="mb-5 flex items-center justify-between">
          <h2 id="monitor-modal-title" className="text-lg font-semibold text-zinc-100">
            {initial ? "Edit Monitor" : "Create Monitor"}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded p-1 text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {errorMessage && (
          <div className="mb-4 rounded border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300">
            {errorMessage}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="monitor-name" className="mb-1 block text-xs font-medium text-zinc-300">
              Monitor Name
            </label>
            <input
              id="monitor-name"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Production API Health"
              className="w-full rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <div>
              <label
                htmlFor="monitor-method"
                className="mb-1 block text-xs font-medium text-zinc-300"
              >
                Method
              </label>
              <select
                id="monitor-method"
                value={httpMethod}
                onChange={(e) => setHttpMethod(e.target.value as HTTPMethod)}
                className="w-full rounded border border-[#262d38] bg-[#0b0d10] px-2.5 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
              >
                {METHODS.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-3">
              <label htmlFor="monitor-url" className="mb-1 block text-xs font-medium text-zinc-300">
                Target URL (HTTP/HTTPS)
              </label>
              <input
                id="monitor-url"
                type="url"
                required
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://api.example.com/health"
                className="w-full rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label
                htmlFor="monitor-interval"
                className="mb-1 block text-xs font-medium text-zinc-300"
              >
                Interval (sec)
              </label>
              <input
                id="monitor-interval"
                type="number"
                min={30}
                max={86400}
                value={intervalSeconds}
                onChange={(e) => setIntervalSeconds(Number(e.target.value))}
                className="w-full rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
              />
            </div>
            <div>
              <label
                htmlFor="monitor-timeout"
                className="mb-1 block text-xs font-medium text-zinc-300"
              >
                Timeout (ms)
              </label>
              <input
                id="monitor-timeout"
                type="number"
                min={1000}
                max={30000}
                step={500}
                value={timeoutMs}
                onChange={(e) => setTimeoutMs(Number(e.target.value))}
                className="w-full rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
              />
            </div>
            <div>
              <label
                htmlFor="monitor-codes"
                className="mb-1 block text-xs font-medium text-zinc-300"
              >
                Expected Status
              </label>
              <input
                id="monitor-codes"
                value={statusCodesText}
                onChange={(e) => setStatusCodesText(e.target.value)}
                placeholder="200, 204"
                className="w-full rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded border border-[#262d38] px-4 py-2 text-sm text-zinc-300 hover:bg-zinc-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="rounded bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-500 disabled:opacity-50"
            >
              {isSubmitting ? "Saving..." : initial ? "Save Changes" : "Create Monitor"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
