import { useState, type FormEvent } from "react";
import { Shield, Sparkles } from "lucide-react";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export function LoginPage() {
  const { login, register, startDemo } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register(email, fullName, password);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Authentication failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDemo = async () => {
    setError(null);
    setBusy(true);
    try {
      await startDemo();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Demo login unavailable.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#0b0d10] px-4">
      <div className="w-full max-w-md rounded-xl border border-[#1e242d] bg-[#12161c] p-8 shadow-2xl">
        <div className="mb-6 flex flex-col items-center text-center">
          <img src="/logo.png" alt="WatchDog" className="mb-4 h-14 w-auto object-contain" />
          <p className="text-sm text-zinc-400">
            Website &amp; API Availability Monitoring Platform
          </p>
        </div>

        <button
          type="button"
          onClick={() => void handleDemo()}
          disabled={busy}
          className="mb-6 flex w-full items-center justify-center gap-2 rounded-md border border-teal-500/40 bg-teal-500/10 px-4 py-2.5 text-sm font-medium text-teal-300 transition hover:bg-teal-500/20 disabled:opacity-50"
        >
          <Sparkles className="h-4 w-4" />
          Explore Live Demo (No Sign-Up)
        </button>

        <div className="mb-5 flex items-center gap-3 text-xs text-zinc-500">
          <div className="h-px flex-1 bg-[#1e242d]" />
          <span>or sign in with credentials</span>
          <div className="h-px flex-1 bg-[#1e242d]" />
        </div>

        {error && (
          <div className="mb-4 rounded border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "register" && (
            <div>
              <label htmlFor="full-name" className="mb-1 block text-xs font-medium text-zinc-300">
                Full Name
              </label>
              <input
                id="full-name"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Alex Rivera"
                className="w-full rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
              />
            </div>
          )}

          <div>
            <label htmlFor="email" className="mb-1 block text-xs font-medium text-zinc-300">
              Email
            </label>
            <input
              id="email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="w-full rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="password" className="mb-1 block text-xs font-medium text-zinc-300">
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              minLength={mode === "register" ? 12 : 1}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={mode === "register" ? "Minimum 12 characters" : "Enter password"}
              className="w-full rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={busy}
            className="flex w-full items-center justify-center gap-2 rounded-md bg-zinc-100 px-4 py-2 text-sm font-semibold text-zinc-900 transition hover:bg-white disabled:opacity-50"
          >
            <Shield className="h-4 w-4" />
            {busy ? "Working..." : mode === "login" ? "Sign In" : "Create Account"}
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-zinc-400">
          {mode === "login" ? "Need an account?" : "Already registered?"}{" "}
          <button
            type="button"
            onClick={() => {
              setMode(mode === "login" ? "register" : "login");
              setError(null);
            }}
            className="font-medium text-teal-400 hover:underline"
          >
            {mode === "login" ? "Create one" : "Sign in"}
          </button>
        </p>
      </div>
    </div>
  );
}
