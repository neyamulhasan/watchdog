import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Trash2 } from "lucide-react";
import { ApiError, authApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const queryClient = useQueryClient();
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [profileMsg, setProfileMsg] = useState<string | null>(null);
  const [keyName, setKeyName] = useState("");
  const [createdSecret, setCreatedSecret] = useState<string | null>(null);

  const { data: keys = [] } = useQuery({
    queryKey: ["api-keys"],
    queryFn: authApi.listApiKeys,
  });

  const profileMutation = useMutation({
    mutationFn: (name: string) => authApi.updateMe(name),
    onSuccess: async () => {
      await refreshUser();
      setProfileMsg("Profile updated.");
    },
    onError: (err) => setProfileMsg(err instanceof ApiError ? err.message : "Update failed."),
  });

  const createKeyMutation = useMutation({
    mutationFn: (name: string) => authApi.createApiKey(name, ["monitors:read", "monitors:write"]),
    onSuccess: async (created) => {
      setCreatedSecret(created.secret_key);
      setKeyName("");
      await queryClient.invalidateQueries({ queryKey: ["api-keys"] });
    },
  });

  const revokeKeyMutation = useMutation({
    mutationFn: (id: string) => authApi.revokeApiKey(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["api-keys"] }),
  });

  const handleProfile = (e: FormEvent) => {
    e.preventDefault();
    setProfileMsg(null);
    profileMutation.mutate(fullName);
  };

  const handleCreateKey = (e: FormEvent) => {
    e.preventDefault();
    if (!keyName.trim()) return;
    createKeyMutation.mutate(keyName.trim());
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">Settings</h1>
        <p className="text-sm text-zinc-400">Account profile and programmatic API keys.</p>
      </div>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-zinc-300">
          Profile
        </h2>
        <form onSubmit={handleProfile} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Email</label>
              <input
                disabled
                value={user?.email ?? ""}
                className="w-full rounded border border-[#262d38] bg-[#0b0d10]/60 px-3 py-2 text-sm text-zinc-400"
              />
            </div>
            <div>
              <label htmlFor="profile-name" className="mb-1 block text-xs text-zinc-300">
                Full Name
              </label>
              <input
                id="profile-name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
              />
            </div>
          </div>
          {profileMsg && <p className="text-xs text-teal-400">{profileMsg}</p>}
          <button
            type="submit"
            disabled={profileMutation.isPending}
            className="rounded bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-500"
          >
            Save Profile
          </button>
        </form>
      </section>

      <section className="rounded-lg border border-[#1e242d] bg-[#12161c] p-5">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-zinc-300">
          API Keys
        </h2>

        {createdSecret && (
          <div className="mb-4 rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
            <p className="font-semibold">Copy your new API key now — it will not be shown again:</p>
            <code className="mt-1 block break-all font-mono text-zinc-100">{createdSecret}</code>
          </div>
        )}

        <form onSubmit={handleCreateKey} className="mb-4 flex gap-2">
          <input
            value={keyName}
            onChange={(e) => setKeyName(e.target.value)}
            placeholder="CI Pipeline Key"
            className="flex-1 rounded border border-[#262d38] bg-[#0b0d10] px-3 py-2 text-sm text-zinc-100 focus:border-teal-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={createKeyMutation.isPending}
            className="inline-flex items-center gap-2 rounded bg-zinc-100 px-4 py-2 text-sm font-semibold text-zinc-900 hover:bg-white"
          >
            <KeyRound className="h-4 w-4" />
            Generate Key
          </button>
        </form>

        <div className="divide-y divide-[#1e242d]">
          {keys.length === 0 && <p className="text-sm text-zinc-400">No active API keys.</p>}
          {keys.map((k) => (
            <div key={k.id} className="flex items-center justify-between py-2.5 text-sm">
              <div>
                <p className="font-medium text-zinc-100">{k.name}</p>
                <p className="font-mono text-xs text-zinc-400">
                  {k.key_prefix}… · {k.scopes.join(", ")}
                </p>
              </div>
              <button
                type="button"
                onClick={() => revokeKeyMutation.mutate(k.id)}
                aria-label="Revoke API key"
                className="rounded border border-red-500/30 p-1.5 text-red-400 hover:bg-red-500/10"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
