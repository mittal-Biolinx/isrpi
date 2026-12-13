"use client";
import { useState } from "react";
import { login } from "@/lib/api";

export default function Login() {
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <div className="min-h-screen grid place-items-center bg-neutral-50 p-4">
      <form className="w-full max-w-sm bg-white border-t-8 border-accent p-6 shadow-sm"
        onSubmit={async (e) => {
          e.preventDefault(); setBusy(true); setErr("");
          const f = new FormData(e.currentTarget);
          try { await login(String(f.get("email")), String(f.get("password"))); window.location.href = "/"; }
          catch (x: any) { setErr(x.message); } finally { setBusy(false); }
        }}>
        <h1 className="text-2xl font-extrabold">ISRIP</h1>
        <p className="text-sm text-neutral-600 mb-5">India Scientific Research Intelligence Platform</p>
        <label className="block text-sm font-semibold mb-1" htmlFor="email">Email</label>
        <input id="email" name="email" type="email" required className="input w-full mb-3" autoComplete="username" />
        <label className="block text-sm font-semibold mb-1" htmlFor="password">Password</label>
        <input id="password" name="password" type="password" required className="input w-full mb-4" autoComplete="current-password" />
        {err && <p className="text-accent text-sm mb-3">{err}</p>}
        <button className="btn btn-red w-full justify-center" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        <p className="text-xs text-neutral-500 mt-4">Researchers can request a correction or removal of their record <a className="lnk" href="/correction">here</a>.</p>
      </form>
    </div>
  );
}
