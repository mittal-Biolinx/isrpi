"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, download } from "@/lib/api";
import { ErrorBox, Grade, Pager } from "@/components/ui";

export default function Commercial() {
  const [level, setLevel] = useState("researcher");
  const [territory, setTerritory] = useState("");
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<any>(null);
  const [terr, setTerr] = useState<any[]>([]);
  const [sum, setSum] = useState<any>(null);
  const [maps, setMaps] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const qs = () => new URLSearchParams({ level, page: String(page), ...(territory && { territory_id: territory }), ...(status && { status }), ...(category && { category }) }).toString();
  const load = () => {
    api(`/commercial/leads?${qs()}`).then(setData).catch((e) => setErr(e.message));
    api("/commercial/summary").then(setSum).catch(() => {});
  };
  useEffect(() => { api("/commercial/territories").then(setTerr).catch(() => {}); api("/commercial/mappings").then(setMaps).catch(() => {}); }, []);
  useEffect(load, [level, territory, status, category, page]);
  const patch = async (id: number, json: any) => { await api(`/commercial/leads/${id}`, { method: "PATCH", json }); load(); };
  return (
    <div>
      <h1 className="page">Biolinx commercial intelligence</h1>
      <p className="sub">Separate from the national directory. Leads are built only from sources whose licence allows commercial use. Relevance is an indicator from documented research, not proof of buying intent. Nothing here sends emails or messages.</p>
      <ErrorBox error={err} />{msg && <p className="text-sm mb-2">{msg}</p>}
      <div className="flex flex-wrap gap-2 mb-4 items-center">
        <button className="btn" onClick={async () => { const r = await api("/commercial/leads/rebuild", { method: "POST" }); setMsg(`Leads rebuilt: ${JSON.stringify(r)}`); load(); }}>Rebuild leads from current data</button>
        <button className="btn" onClick={() => download("/commercial/leads/export", { level, territory_id: territory ? Number(territory) : null, status: status || null, category: category || null }, "biolinx-leads.xlsx").catch((e) => setErr(e.message))}>Export to Excel</button>
        <span className="text-sm text-neutral-600">Zoho CRM: {sum?.zoho_crm?.status ?? "…"}</span>
      </div>
      {sum && <div className="grid md:grid-cols-2 gap-4 mb-6 text-sm">
        <div className="card"><b>Leads by status</b>{Object.entries(sum.by_status).map(([k, v]) => <div key={k}>{k}: {String(v)}</div>)}{Object.keys(sum.by_status).length === 0 && <div>No leads yet.</div>}</div>
        <div className="card"><b>Researchers by product category</b>{sum.by_category.slice(0, 10).map(([k, v]: any) => <div key={k}>{k}: {v}</div>)}</div></div>}
      <div className="flex flex-wrap gap-2 mb-3">
        <select className="input" value={level} onChange={(e) => { setLevel(e.target.value); setPage(1); }}><option value="researcher">Researcher-level</option><option value="institution">Institution-level</option></select>
        <select className="input" value={territory} onChange={(e) => { setTerritory(e.target.value); setPage(1); }}><option value="">All territories</option>{terr.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
        <select className="input" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}><option value="">Any status</option>{["new", "qualified", "disqualified", "in_crm"].map((s) => <option key={s}>{s}</option>)}</select>
        <select className="input" value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}><option value="">All product categories</option>{[...new Set(maps.map((m) => m.product_category))].sort().map((c) => <option key={c}>{c}</option>)}</select>
      </div>
      {data && (<>
        <p className="text-sm mb-2">{data.total} leads. {data.note}</p>
        <div className="overflow-x-auto"><table className="tbl"><thead><tr><th>{level === "institution" ? "Institution" : "Researcher"}</th><th>Location</th><th>Product categories</th><th>Why</th><th>Score</th><th>Territory</th><th>Status</th><th>Follow-up</th><th>Assigned to</th></tr></thead>
          <tbody>{data.items.map((l: any) => <tr key={l.id}>
            <td>{l.researcher_id ? <><Link className="lnk" href={`/researchers/${l.researcher_id}`}>{l.researcher}</Link> <Grade g={l.verification} /><div className="text-xs">{l.designation}{l.department ? `, ${l.department}` : ""}</div><div className="text-xs">{l.institution}</div></> : <Link className="lnk" href={`/institutions/${l.institution_id}`}>{l.institution}</Link>}</td>
            <td className="text-xs">{l.city}, {l.state}</td><td className="text-xs">{l.categories.join(", ")}</td>
            <td className="text-xs max-w-xs">{l.relevance.slice(0, 3).map((x: any, i: number) => <div key={i}>{x.activity}{x.terms ? `: ${[].concat(x.terms).join(", ")}` : ""}{x.evidence_url && <> (<a className="lnk" href={x.evidence_url} target="_blank" rel="noreferrer">source</a>)</>}</div>)}</td>
            <td className="tabular-nums">{l.score?.toFixed?.(1) ?? l.score}</td><td className="text-xs">{l.territory ?? "–"}</td>
            <td><select className="input text-xs" value={l.crm_status} onChange={(e) => patch(l.id, { crm_status: e.target.value })}>{["new", "qualified", "disqualified", "in_crm"].map((s) => <option key={s}>{s}</option>)}</select></td>
            <td><select className="input text-xs" value={l.follow_up_status} onChange={(e) => patch(l.id, { follow_up_status: e.target.value })}>{["none", "planned", "contacted", "meeting", "closed"].map((s) => <option key={s}>{s}</option>)}</select></td>
            <td><input className="input text-xs w-28" defaultValue={l.assigned_to ?? ""} onBlur={(e) => e.target.value !== (l.assigned_to ?? "") && patch(l.id, { assigned_to: e.target.value })} /></td></tr>)}</tbody></table></div>
        <Pager page={page} total={data.total} size={50} onPage={setPage} /></>)}
      <section className="mt-8"><h2 className="font-bold mb-2">Research activity → product category mapping ({maps.length})</h2>
        <table className="tbl"><thead><tr><th>Research activity</th><th>Trigger terms</th><th>Product category</th><th>Application</th></tr></thead>
          <tbody>{maps.map((m) => <tr key={m.id}><td>{m.activity}</td><td className="text-xs">{m.trigger_terms.join(", ")}</td><td>{m.product_category}</td><td className="text-xs">{m.application}</td></tr>)}</tbody></table></section>
    </div>
  );
}
