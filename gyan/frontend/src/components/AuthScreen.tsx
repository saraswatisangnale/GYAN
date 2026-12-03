import { useState } from "react";
import { ApiError, api } from "../api/client";
import type { User } from "../api/types";

export function AuthScreen({ onAuthed }: { onAuthed: (u: User) => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const user = mode === "login" ? await api.login(email, password) : await api.register(email, password);
      onAuthed(user);
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="grid min-h-full place-items-center px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 text-center">
          <div className="mx-auto grid size-12 place-items-center rounded-2xl bg-gradient-to-br from-violet-deep to-cyan-accent/70 text-lg font-bold text-white">Æ</div>
          <h1 className="mt-4 text-xl font-semibold tracking-[0.25em]">GYAN</h1>
          <p className="mt-1 text-sm text-ink-400">Answers you can inspect.</p>
        </div>
        <form onSubmit={submit} className="space-y-4 rounded-2xl border border-ink-800 bg-ink-900 p-6">
          <h2 className="text-base font-medium">{mode === "login" ? "Sign in" : "Create an account"}</h2>
          <div>
            <label htmlFor="email" className="mb-1 block text-sm text-ink-300">Email</label>
            <input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-md border border-ink-700 bg-ink-950 px-3 py-2 text-sm" />
          </div>
          <div>
            <label htmlFor="password" className="mb-1 block text-sm text-ink-300">Password</label>
            <input id="password" type="password" required minLength={mode === "register" ? 10 : undefined}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              value={password} onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-md border border-ink-700 bg-ink-950 px-3 py-2 text-sm" />
            {mode === "register" && <p className="mt-1 text-xs text-ink-400">At least 10 characters.</p>}
          </div>
          {error && <p role="alert" className="text-sm text-bad">{error}</p>}
          <button type="submit" disabled={busy}
            className="w-full rounded-md bg-violet-deep py-2 text-sm font-medium text-white transition hover:bg-violet-accent disabled:opacity-60">
            {busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}
          </button>
          <p className="text-center text-sm text-ink-400">
            {mode === "login" ? "New here? " : "Already have an account? "}
            <button type="button" className="text-cyan-accent hover:underline"
              onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(null); }}>
              {mode === "login" ? "Create an account" : "Sign in"}
            </button>
          </p>
        </form>
      </div>
    </main>
  );
}
