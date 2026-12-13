"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, fmtDate } from "@/lib/api";
import { ErrorBox, Pager } from "@/components/ui";

export default function Phd() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [sup, setSup] = useState("");
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    const p = new URLSearchParams({ page: String(page), size: "25" });
    if (status) p.set("status", status); if (q) p.set("q", q); if (sup) p.set("supervisor", sup);
    api(`/phd?${p}`).then(setD).catch((e) => setErr(e.message));
  }, [page, status, q, sup]);
  return (
    <div>
      <h1 className="page">PhD scholars</h1>
      <p className="sub">“Current” means the scholar is listed on a current official page at the last crawl. Old publications are never used to infer current status.</p>
      <div className="flex flex-wrap gap-2 mb-3">
        <input className="input" placeholder="Name, topic or thesis" onChange={(e) => { setPage(1); setQ(e.target.value); }} />
        <input className="input" placeholder="Supervisor" onChange={(e) => { setPage(1); setSup(e.target.value); }} />
        <select className="input" value={status} onChange={(e) => { setPage(1); setStatus(e.target.value); }}><option value="">All statuses</option><option value="current">Current</option><option value="historical">Historical</option><option value="unverified">Unverified</option><option value="completed">Completed</option></select>
      </div>
      <ErrorBox error={err} />
      {d && (<><div className="overflow-x-auto"><table className="tbl"><thead><tr><th>Scholar</th><th>Institution</th><th>Supervisor</th><th>Topic / thesis</th><th>Registered</th><th>Status</th><th>Source</th></tr></thead>
        <tbody>{d.items.map((p: any) => <tr key={p.id}><td><Link className="lnk" href={`/researchers/${p.scholar_id}`}>{p.scholar}</Link></td><td>{p.institution}</td>
          <td>{p.supervisor_id ? <Link className="lnk" href={`/researchers/${p.supervisor_id}`}>{p.supervisor_name}</Link> : p.supervisor_name || "–"}</td>
          <td>{p.topic || p.thesis_title || "–"}</td><td>{p.registration_year || "–"}</td><td>{p.status}<div className="text-xs text-neutral-500">{fmtDate(p.last_verified_at)}</div></td>
          <td>{p.source_url ? <a className="lnk text-xs" href={p.source_url} target="_blank" rel="noreferrer">source</a> : "–"}</td></tr>)}</tbody></table></div>
        {d.items.length === 0 && <p className="text-neutral-600 py-4">No PhD scholar records yet.</p>}
        <Pager page={page} total={d.total} size={25} onPage={setPage} /></>)}
    </div>
  );
}
