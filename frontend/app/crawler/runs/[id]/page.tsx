"use client";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import { api, fmtDate } from "@/lib/api";
import { ErrorBox, Kpi } from "@/components/ui";

export default function Run({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [r, setR] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api(`/crawl/runs/${id}`).then(setR).catch((e) => setErr(e.message)); }, [id]);
  if (err) return <ErrorBox error={err} />;
  if (!r) return <p>Loading…</p>;
  const rep = r.report || {};
  return (
    <div>
      <p className="text-sm"><Link className="lnk" href="/crawler">← Crawler</Link></p>
      <h1 className="page mt-2">Run #{r.id}: {r.institution}</h1>
      <p className="sub">{r.status} · {fmtDate(r.started_at)} → {fmtDate(r.finished_at)}{rep.budget_exhausted ? " · page budget reached (more pages remain)" : ""}</p>
      <ErrorBox error={r.error} />
      <div className="grid grid-cols-2 md:grid-cols-6 gap-x-6 mb-6">
        <Kpi label="Pages fetched" value={r.pages_fetched} /><Kpi label="Unchanged (skipped)" value={r.pages_unchanged} /><Kpi label="Blocked" value={r.pages_blocked} />
        <Kpi label="Failed" value={r.pages_failed} /><Kpi label="New researchers" value={r.researchers_created} /><Kpi label="Updated" value={r.researchers_updated} />
      </div>
      <div className="grid md:grid-cols-2 gap-4 mb-6 text-sm">
        <div className="card"><b>Page types</b>{Object.entries(rep.page_types || {}).map(([k, v]) => <div key={k}>{k}: {String(v)}</div>)}</div>
        <div className="card"><b>Changes</b><div>Designation changes: {rep.designation_changes ?? 0}</div><div>Not seen on source (sent to review): {(rep.not_seen || []).length}</div><div>New departments/labs: {rep.new_units ?? 0}</div><div>Broken URLs: {(rep.broken || []).length}</div><div>Extraction: {JSON.stringify(rep.extraction || {})}</div></div>
      </div>
      {(rep.blocked || []).length > 0 && <section className="mb-6"><h2 className="font-bold mb-2">Blocked (respected, not bypassed)</h2>{rep.blocked.map((b: any, i: number) => <div key={i} className="text-sm border-b py-1 break-all">{b.url}: <span className="text-accent">{b.reason}</span></div>)}</section>}
      <section><h2 className="font-bold mb-2">Pages</h2><div className="overflow-x-auto"><table className="tbl"><thead><tr><th>URL</th><th>Type</th><th>Score</th><th>HTTP</th><th>Note</th></tr></thead>
        <tbody>{r.pages.map((p: any) => <tr key={p.url}><td className="break-all text-xs"><a className="lnk" href={p.url} target="_blank" rel="noreferrer">{p.url}</a><div className="text-neutral-500">{p.title}</div></td><td>{p.type}</td><td>{p.score?.toFixed(1)}</td><td>{p.status ?? "–"}</td><td className="text-xs text-accent">{p.error}{p.gone ? " (gone)" : ""}</td></tr>)}</tbody></table></div></section>
    </div>
  );
}
