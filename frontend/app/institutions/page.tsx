"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, fmtDate, getUser } from "@/lib/api";
import { ErrorBox, Pager } from "@/components/ui";

const AGENCIES = ["CSIR", "ICMR", "DBT / BRIC", "ICAR", "DAE", "DST", "Ministry of Education", "Ministry of Education (UGC)"];

export default function Institutions() {
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [agency, setAgency] = useState("");
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  const [adding, setAdding] = useState(false);
  const user = getUser();
  const load = () => {
    const p = new URLSearchParams({ page: String(page), size: "50" });
    if (q) p.set("q", q); if (agency) p.set("agency", agency);
    api(`/institutions?${p}`).then(setD).catch((e) => setErr(e.message));
  };
  useEffect(load, [page, q, agency]);
  return (
    <div>
      <h1 className="page">Institutions</h1>
      <p className="sub">The master registry. Pilot institutions were verified against official agency lists or their own homepages.</p>
      <div className="flex flex-wrap gap-2 mb-3">
        <input className="input" placeholder="Name, short name or city" onChange={(e) => { setPage(1); setQ(e.target.value); }} />
        <select className="input" value={agency} onChange={(e) => { setPage(1); setAgency(e.target.value); }}><option value="">All agencies</option>{AGENCIES.map((a) => <option key={a}>{a}</option>)}</select>
        {user?.permissions.includes("curate") && <button className="btn btn-red" onClick={() => setAdding(!adding)}>Add institution</button>}
      </div>
      {adding && (
        <form className="card grid md:grid-cols-3 gap-2 mb-4" onSubmit={async (e) => {
          e.preventDefault(); const f = Object.fromEntries(new FormData(e.currentTarget)) as any;
          try { await api("/institutions", { method: "POST", json: { ...f, disciplines: f.disciplines ? String(f.disciplines).split(";").map((s: string) => s.trim()) : [] } }); setAdding(false); load(); } catch (x: any) { setErr(x.message); }
        }}>
          <input name="name" required className="input" placeholder="Full name *" />
          <input name="short_name" className="input" placeholder="Short name" />
          <input name="website" type="url" className="input" placeholder="Official website https://…" />
          <input name="agency" className="input" placeholder="Agency / parent (e.g. CSIR)" />
          <input name="category" className="input" placeholder="Category (e.g. State university)" />
          <input name="city" className="input" placeholder="City" />
          <input name="state" className="input" placeholder="State" />
          <input name="directory_url" type="url" className="input" placeholder="Faculty directory URL (optional)" />
          <input name="source_url" className="input" placeholder="Where was this verified? (URL)" />
          <input name="disciplines" className="input md:col-span-2" placeholder="Disciplines separated by ;" />
          <button className="btn btn-red">Save and register for crawling</button>
        </form>)}
      <ErrorBox error={err} />
      {d && (<><div className="overflow-x-auto"><table className="tbl"><thead><tr><th>#</th><th>Institution</th><th>Agency</th><th>City, state</th><th>Researchers</th><th>Units</th><th>Last crawled</th><th>Website</th></tr></thead>
        <tbody>{d.items.map((i: any) => <tr key={i.id}><td>{i.pilot_rank || ""}</td><td><Link className="lnk font-semibold" href={`/institutions/${i.id}`}>{i.short_name}</Link><div>{i.name}</div>{i.access_note && <div className="text-xs text-accent">{i.access_note}</div>}</td>
          <td>{i.agency}</td><td>{i.city}, {i.state}</td><td className="tabular-nums">{i.researchers}</td><td className="tabular-nums">{i.units}</td><td>{fmtDate(i.last_crawled_at)}</td>
          <td>{i.website && <a className="lnk text-xs break-all" href={i.website} target="_blank" rel="noreferrer">{i.website.replace(/^https?:\/\//, "")}</a>}</td></tr>)}</tbody></table></div>
        <Pager page={page} total={d.total} size={50} onPage={setPage} /></>)}
    </div>
  );
}
