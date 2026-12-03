import { X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ApiError, api } from "../api/client";
import type { Meta, User } from "../api/types";
import { ProviderBadge } from "./ProviderBadge";

interface Props {
  user: User;
  meta: Meta | null;
  onClose: () => void;
  onAccountDeleted: () => void;
}

export function SettingsDialog({ user, meta, onClose, onAccountDeleted }: Props) {
  const [password, setPassword] = useState("");
  const [confirmText, setConfirmText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    panelRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function deleteAccount(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.deleteAccount(password);
      onAccountDeleted();
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-20 grid place-items-center bg-black/60 p-4" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div ref={panelRef} tabIndex={-1} role="dialog" aria-modal="true" aria-labelledby="settings-title"
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-ink-700 bg-ink-900 p-6 shadow-2xl focus:outline-none">
        <div className="flex items-center justify-between">
          <h2 id="settings-title" className="text-lg font-semibold">Settings & privacy</h2>
          <button type="button" aria-label="Close settings" onClick={onClose} className="rounded p-1 text-ink-400 hover:text-ink-100"><X size={18} /></button>
        </div>

        <section className="mt-5">
          <h3 className="text-xs uppercase tracking-wider text-ink-400">Model provider</h3>
          {meta ? (
            <div className="mt-2 space-y-2 text-sm text-ink-300">
              <ProviderBadge meta={meta} />
              {meta.is_language_model && <p>{meta.provider_note}</p>}
              <p className="text-xs text-ink-400">Configured on the server (<code className="font-mono">AETHER_LLM_PROVIDER</code>); not changeable from the browser.</p>
              <p className="text-xs text-ink-400">Phase: {meta.phase}</p>
            </div>
          ) : <p className="mt-2 text-sm text-ink-400">Unavailable.</p>}
        </section>

        <section className="mt-6">
          <h3 className="text-xs uppercase tracking-wider text-ink-400">What is stored</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink-300">
            <li>Your account email and a salted scrypt hash of your password.</li>
            <li>Your conversations, including edited and regenerated versions (kept hidden for audit until you delete the conversation).</li>
            <li>Token counts and estimated cost per reply. Server logs record request ids and timings, not message text.</li>
          </ul>
        </section>

        <section className="mt-6 rounded-xl border border-bad/40 p-4">
          <h3 className="text-sm font-semibold text-bad">Delete account</h3>
          <p className="mt-1 text-sm text-ink-300">
            Permanently deletes <strong>{user.email}</strong>, every project, conversation and usage record. This cannot be undone.
          </p>
          <form onSubmit={deleteAccount} className="mt-3 space-y-2">
            <label htmlFor="del-confirm" className="block text-xs text-ink-400">Type DELETE to confirm</label>
            <input id="del-confirm" value={confirmText} onChange={(e) => setConfirmText(e.target.value)}
              className="w-full rounded-md border border-ink-700 bg-ink-950 px-3 py-1.5 text-sm" />
            <label htmlFor="del-password" className="block text-xs text-ink-400">Password</label>
            <input id="del-password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-md border border-ink-700 bg-ink-950 px-3 py-1.5 text-sm" />
            {error && <p role="alert" className="text-sm text-bad">{error}</p>}
            <button type="submit" disabled={busy || confirmText !== "DELETE" || !password}
              className="rounded-md bg-bad px-3 py-1.5 text-sm font-medium text-ink-950 disabled:opacity-40">
              {busy ? "Deleting…" : "Delete my account and data"}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
