"use client";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import { api, fmtDate, getUser } from "@/lib/api";
import { ErrorBox, Pager, ResearcherTable } from "@/components/ui";

export default function Institution({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [i, setI] = useState<any>(null);
  const [rs, setRs] = useState<any>(null);
  const [page, setPage] = useState(1);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const user = getUser();
  useEffect(() => { api(`/institutions/${id}`).then(setI).catch((e) => setErr(e.message)); }, [id]);
  useEffect(() => { api(`/researchers?institution_id=${id}&page=${page}&size=25`).then(setRs).catch(() => {}); }, [id, page]);
  if (err) return <ErrorBox error={err} />;
  if (!i) return <p>Loading…</p>;
  return (
    <div>
      <p className="text-sm"><Link className="lnk" href="/institutions">← Institutions</Link></p>
      <h1 className="page mt-2">{i.name}</h1>
      <p className="sub">{[i.parent?.name, i.category, `${i.city}, ${i.state}`].filter(Boolean).join(" · ")}</p>
      <div className="grid md:grid-cols-3 gap-4 mb-6 text-sm">
        <div className="card"><b>Website</b><div className="break-all">{i.website ? <a className="lnk" href={i.website} target="_blank" rel="noreferrer">{i.website}</a> : "–"}</div>
          <b className="block mt-2">Verified from</b><div className="break-all">{i.source_url?.startsWith("http") ? <a className="lnk" href={i.source_url} target="_blank" rel="noreferrer">{i.source_url}</a> : (i.source_url || "–")}</div>
          {i.access_note && <p className="text-accent mt-2">{i.access_note}</p>}</div>
        <div className="card"><b>Disciplines</b><div>{(i.disciplines || []).map((d: string) => <span key={d} className="tag">{d}</span>)}</div>
          <b className="block mt-2">Researchers (current)</b><div className="text-2xl font-extrabold">{i.researchers}</div></div>
        <div className="card"><b>Crawling</b>
          {i.crawl_targets.map((t: any) => (<div key={t.id} className="mt-1">
            <div className="break-all">{t.start_url}</div><div className="text-neutral-500">{t.schedule} · {t.active ? "active" : "paused"} · last run {fmtDate(t.last_run_at)}</div>
            {user?.permissions.includes("crawl") && <button className="btn mt-2" onClick={async () => { const r = await api(`/crawl/targets/${t.id}/run`, { method: "POST" }); setMsg(`Crawl queued (run #${r.run_id}). The worker will pick it up shortly.`); }}>Run crawl now</button>}
          </div>))}
          {msg && <p className="mt-2">{msg}</p>}</div>
      </div>
      {i.children.length > 0 && <section className="mb-6"><h2 className="font-bold mb-2">Member institutions</h2>{i.children.map((c: any) => <Link key={c.id} className="tag hover:border-neutral-900" href={`/institutions/${c.id}`}>{c.short_name || c.name}</Link>)}</section>}
      <section className="mb-6"><h2 className="font-bold mb-2">Departments, centres and laboratories ({i.units.length})</h2>
        {i.units.length ? i.units.map((u: any) => <span key={u.id} className="tag">{u.name} <span className="text-neutral-500">({u.kind})</span></span>) : <p className="text-sm text-neutral-500">None discovered yet.</p>}</section>
      <section><h2 className="font-bold mb-2">Researchers</h2>{rs && <><ResearcherTable items={rs.items} /><Pager page={page} total={rs.total} size={25} onPage={setPage} /></>}</section>
    </div>
  );
}
