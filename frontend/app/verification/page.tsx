"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, fmtDate, getUser } from "@/lib/api";
import { ErrorBox, Grade } from "@/components/ui";

const REASONS: Record<string, string> = { low_confidence: "Low confidence", duplicate: "Possible duplicate", designation_change: "Designation changed", not_seen_on_source: "No longer on source page", verified_field_change: "Change to verified field", correction_request: "Correction request" };

export default function Verification() {
  const [tab, setTab] = useState("review");
  const [items, setItems] = useState<any>(null);
  const [dups, setDups] = useState<any[]>([]);
  const [corr, setCorr] = useState<any[]>([]);
  const [reason, setReason] = useState("");
  const [err, setErr] = useState("");
  const can = getUser()?.permissions.includes("curate");
  const load = () => {
    api(`/review?status=open${reason ? `&reason=${reason}` : ""}`).then(setItems).catch((e) => setErr(e.message));
    api("/duplicates").then(setDups).catch(() => {});
    if (can) api("/corrections").then(setCorr).catch(() => {});
  };
  useEffect(load, [reason]);
  const act = async (id: number, action: string) => { await api(`/review/${id}`, { method: "POST", json: { action } }); load(); };
  return (
    <div>
      <h1 className="page">Data verification</h1>
      <p className="sub">Nothing uncertain is changed or merged automatically. It waits here for a person to decide.</p>
      <div className="flex gap-1 mb-4">{[["review", `Review queue (${items?.total ?? "…"})`], ["dups", `Duplicates (${dups.length})`], ["corr", `Correction requests (${corr.filter((c) => c.status === "open").length})`]].map(([k, l]) => <button key={k} className={`btn ${tab === k ? "bg-neutral-900 text-white" : ""}`} onClick={() => setTab(k)}>{l}</button>)}</div>
      <ErrorBox error={err} />
      {tab === "review" && items && (<>
        <select className="input mb-3" value={reason} onChange={(e) => setReason(e.target.value)}><option value="">All reasons</option>{Object.entries(REASONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        <table className="tbl"><thead><tr><th>Record</th><th>Reason</th><th>Detail</th><th>Raised</th><th></th></tr></thead>
          <tbody>{items.items.map((x: any) => <tr key={x.id}><td><Link className="lnk" href={`/researchers/${x.entity_id}`}>{x.name || `#${x.entity_id}`}</Link></td><td>{REASONS[x.reason] || x.reason}</td>
            <td className="text-xs break-all">{x.reason === "designation_change" ? `${x.detail.old} → ${x.detail.new}` : JSON.stringify(x.detail)}</td><td className="text-xs">{fmtDate(x.created_at)}</td>
            <td>{can && <div className="flex flex-wrap gap-1"><button className="btn" onClick={() => act(x.id, "resolve")}>Accept</button><button className="btn" onClick={() => act(x.id, "verify")}>Verify (A)</button>{x.reason === "not_seen_on_source" && <button className="btn" onClick={() => act(x.id, "mark_historical")}>Mark historical</button>}<button className="btn" onClick={() => act(x.id, "dismiss")}>Dismiss</button></div>}</td></tr>)}</tbody></table>
        {items.items.length === 0 && <p className="text-neutral-600 py-3">Queue is empty.</p>}</>)}
      {tab === "dups" && (<div className="space-y-3">{dups.map((d) => (
        <div key={d.id} className="card"><div className="text-sm mb-2">Score {d.score} · {d.reasons.join(", ")}</div>
          <div className="grid md:grid-cols-2 gap-3">{[d.a, d.b].map((r: any) => r && <div key={r.id} className="border p-2 text-sm"><Link className="lnk font-semibold" href={`/researchers/${r.id}`}>{r.full_name}</Link> <Grade g={r.verification} /><div>{r.designation} · {r.institution}</div><div className="text-xs">{(r.specialisations || []).join(", ")}</div>
            {can && <button className="btn mt-2" onClick={async () => { await api(`/duplicates/${d.id}`, { method: "POST", json: { decision: "merge", keep_id: r.id } }); load(); }}>Same person: keep this one</button>}</div>)}</div>
          {can && <button className="btn mt-2" onClick={async () => { await api(`/duplicates/${d.id}`, { method: "POST", json: { decision: "distinct" } }); load(); }}>Different people</button>}</div>))}
        {dups.length === 0 && <p className="text-neutral-600">No pending duplicate pairs.</p>}</div>)}
      {tab === "corr" && (<table className="tbl"><thead><tr><th>Received</th><th>Type</th><th>Record</th><th>From</th><th>Message</th><th>Status</th><th></th></tr></thead>
        <tbody>{corr.map((c) => <tr key={c.id}><td className="text-xs">{fmtDate(c.created_at)}</td><td>{c.kind}</td><td>{c.researcher_id ? <Link className="lnk" href={`/researchers/${c.researcher_id}`}>#{c.researcher_id}</Link> : "–"}</td><td>{c.requester_name}<div className="text-xs">{c.requester_email}</div></td><td className="text-sm">{c.message}</td><td>{c.status}</td>
          <td>{c.status === "open" && <div className="flex gap-1"><button className="btn" onClick={async () => { await api(`/corrections/${c.id}`, { method: "POST", json: { status: "resolved", resolution: c.kind === "removal" ? "Record suppressed" : "Corrected" } }); load(); }}>{c.kind === "removal" ? "Remove record" : "Mark done"}</button><button className="btn" onClick={async () => { await api(`/corrections/${c.id}`, { method: "POST", json: { status: "rejected" } }); load(); }}>Reject</button></div>}</td></tr>)}</tbody></table>)}
    </div>
  );
}
