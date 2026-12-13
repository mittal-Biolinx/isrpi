"use client";
import { useEffect, useState } from "react";
import { api, fmtDate } from "@/lib/api";
import { ErrorBox } from "@/components/ui";

const ROLES = ["admin", "curator", "viewer", "sales"];

export default function Admin() {
  const [users, setUsers] = useState<any[]>([]);
  const [log, setLog] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [f, setF] = useState({ email: "", name: "", role: "viewer", password: "" });
  const load = () => { api("/users").then(setUsers).catch((e) => setErr(e.message)); api("/audit?limit=200").then(setLog).catch(() => {}); };
  useEffect(load, []);
  const create = async (e: React.FormEvent) => {
    e.preventDefault(); setErr("");
    try { await api("/users", { method: "POST", json: f }); setMsg(`User ${f.email} created.`); setF({ email: "", name: "", role: "viewer", password: "" }); load(); } catch (x: any) { setErr(x.message); }
  };
  return (
    <div>
      <h1 className="page">Administration</h1>
      <p className="sub">Users and roles. Admin: everything. Curator: edit and verify data, run crawls. Viewer: search and export. Sales: viewer plus the Biolinx commercial layer.</p>
      <ErrorBox error={err} />{msg && <p className="text-sm mb-2">{msg}</p>}
      <section className="mb-8"><h2 className="font-bold mb-2">Users</h2>
        <table className="tbl"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Active</th><th>Reset password</th></tr></thead>
          <tbody>{users.map((u) => <tr key={u.id}><td>{u.name}</td><td>{u.email}</td>
            <td><select className="input text-sm" value={u.role} onChange={async (e) => { await api(`/users/${u.id}`, { method: "PATCH", json: { role: e.target.value } }); load(); }}>{ROLES.map((r) => <option key={r}>{r}</option>)}</select></td>
            <td><input type="checkbox" checked={u.is_active} onChange={async (e) => { await api(`/users/${u.id}`, { method: "PATCH", json: { is_active: e.target.checked } }); load(); }} /></td>
            <td><button className="btn text-xs" onClick={async () => { const p = window.prompt("New password (at least 10 characters)"); if (p) { try { await api(`/users/${u.id}`, { method: "PATCH", json: { password: p } }); setMsg("Password changed."); } catch (x: any) { setErr(x.message); } } }}>Set new password</button></td></tr>)}</tbody></table>
        <form onSubmit={create} className="flex flex-wrap gap-2 mt-3 items-end">
          <input className="input" placeholder="Email" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
          <input className="input" placeholder="Name" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
          <select className="input" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>{ROLES.map((r) => <option key={r}>{r}</option>)}</select>
          <input className="input" placeholder="Password (10+ chars)" type="password" minLength={10} required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
          <button className="btn">Add user</button></form></section>
      <section><h2 className="font-bold mb-2">Audit log (latest 200)</h2>
        <table className="tbl"><thead><tr><th>When</th><th>User</th><th>Action</th><th>Record</th><th>Detail</th></tr></thead>
          <tbody>{log.map((a) => <tr key={a.id}><td className="text-xs">{fmtDate(a.at)} {new Date(a.at).toLocaleTimeString("en-IN")}</td><td>#{a.user_id ?? "–"}</td><td>{a.action}</td><td className="text-xs">{a.entity} {a.entity_id}</td><td className="text-xs break-all">{JSON.stringify(a.detail)}</td></tr>)}</tbody></table></section>
    </div>
  );
}
