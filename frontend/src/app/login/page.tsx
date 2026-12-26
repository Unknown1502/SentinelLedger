"use client";

import { useState } from "react";

export default function Login() {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function signIn(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const token = new FormData(event.currentTarget).get("token");
    const response = await fetch("/api/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
    }).catch(() => null);
    if (response?.ok) return window.location.assign("/");
    const body = await response?.json().catch(() => null);
    setError(body?.error?.message ?? "The dashboard cannot be reached.");
    setBusy(false);
  }

  return (
    <main className="mx-auto max-w-md px-6 py-24">
      <h1>SentinelLedger</h1>
      <p className="muted mt-2">Sign in with an API token. It is kept in a cookie that page scripts cannot read.</p>
      <form onSubmit={signIn} className="mt-8">
        <label htmlFor="token">API token</label>
        <input id="token" name="token" type="password" required minLength={32} autoComplete="current-password"
          className="w-full" />
        {error && <p role="alert" className="tone-threat mt-2">{error}</p>}
        <button type="submit" className="primary mt-4" disabled={busy}>{busy ? "Signing in" : "Sign in"}</button>
      </form>
    </main>
  );
}
