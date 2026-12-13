"use client";

export type User = { id: number; email: string; name: string; role: string; permissions: string[] };

const TOKEN = "isrip_token";
const USER = "isrip_user";

export function getToken(): string | null {
  try { return localStorage.getItem(TOKEN); } catch { return null; }
}
export function getUser(): User | null {
  try { const u = localStorage.getItem(USER); return u ? JSON.parse(u) : null; } catch { return null; }
}
export function logout() {
  try { localStorage.removeItem(TOKEN); localStorage.removeItem(USER); } catch {}
  window.location.href = "/login";
}

export async function login(email: string, password: string): Promise<User> {
  const body = new URLSearchParams({ username: email, password });
  const r = await fetch("/api/auth/login", { method: "POST", body });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Login failed");
  const d = await r.json();
  localStorage.setItem(TOKEN, d.access_token);
  localStorage.setItem(USER, JSON.stringify(d.user));
  return d.user;
}

export async function api<T = any>(path: string, opts: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers as Record<string, string>) };
  const t = getToken();
  if (t) headers.Authorization = `Bearer ${t}`;
  let body = opts.body;
  if (opts.json !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.json); }
  const r = await fetch(`/api${path}`, { ...opts, headers, body });
  if (r.status === 401) { logout(); throw new Error("Session expired"); }
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    throw new Error(typeof d.detail === "string" ? d.detail : `Request failed (${r.status})`);
  }
  return r.json();
}

export async function download(path: string, json: unknown, fallbackName: string) {
  const t = getToken();
  const r = await fetch(`/api${path}`, {
    method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${t}` }, body: JSON.stringify(json),
  });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Export failed");
  const blob = await r.blob();
  const cd = r.headers.get("Content-Disposition") || "";
  const name = /filename="([^"]+)"/.exec(cd)?.[1] || fallbackName;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  return { rows: r.headers.get("X-Rows-Exported"), total: r.headers.get("X-Total-Matches") };
}

export const ROLE_LABEL: Record<string, string> = {
  permanent_scientist: "Scientist", principal_scientist: "Principal scientist", research_officer: "Research officer",
  professor: "Professor", associate_professor: "Associate professor", assistant_professor: "Assistant professor",
  phd_scholar: "PhD scholar", jrf: "JRF", srf: "SRF", postdoc: "Postdoc", project_scientist: "Project scientist",
  research_associate: "Research associate", technical_officer: "Technical officer", lab_head: "Lab head",
  principal_investigator: "Principal investigator", research_director: "Director", other: "Other",
};

export const GRADE: Record<string, string> = {
  A: "A · officially verified", B: "B · public source, not independently verified", C: "C · historical / needs review",
};

export function fmtDate(s?: string | null) {
  if (!s) return "–";
  const d = new Date(s);
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export async function downloadGet(path: string, fallbackName: string) {
  const r = await fetch(`/api${path}`, { headers: { Authorization: `Bearer ${getToken()}` } });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Download failed");
  const blob = await r.blob();
  const name = /filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") || "")?.[1] || fallbackName;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
}
