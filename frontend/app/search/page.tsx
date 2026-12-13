"use client";
import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, download, ROLE_LABEL } from "@/lib/api";
import { ErrorBox, Pager, ResearcherTable } from "@/components/ui";

const EXAMPLES = [
  "Show all scientists in India working on monoclonal antibodies",
  "Find PhD scholars working on mammalian cell culture in Maharashtra",
  "List CSIR scientists working on protein purification",
  "Find researchers involved in vaccine development",
  "Show all laboratories conducting chromatography research",
  "Find principal investigators working on bioreactor technology",
];
const STATES = ["Andhra Pradesh","Assam","Chandigarh","Delhi","Goa","Gujarat","Haryana","Himachal Pradesh","Jammu and Kashmir","Jharkhand","Karnataka","Kerala","Madhya Pradesh","Maharashtra","Manipur","Odisha","Puducherry","Punjab","Rajasthan","Tamil Nadu","Telangana","Uttar Pradesh","Uttarakhand","West Bengal"];
const AGENCIES = ["CSIR","ICMR","DBT / BRIC","ICAR","DAE","DST","IIT","IISER","Central university"];

function SearchInner() {
  const sp = useSearchParams();
  const [q, setQ] = useState(sp.get("q") || "");
  const [f, setF] = useState<any>({ states: [], roles: [], agency: "", verification: "", include_historical: false, unit: "" });
  const [page, setPage] = useState(1);
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const body = useCallback((p = page) => ({ q, ...f, agency: f.agency || null, verification: f.verification || null, unit: f.unit || null, page: p, size: 25 }), [q, f, page]);
  const run = useCallback((p = 1) => { setPage(p); setErr(""); api("/search", { method: "POST", json: body(p) }).then(setRes).catch((e) => setErr(e.message)); }, [body]);
  useEffect(() => { run(1); /* eslint-disable-next-line */ }, [sp]);
  return (
    <div>
      <h1 className="page">Researcher directory</h1>
      <p className="sub">Search in plain English or with filters. Related scientific terms are included automatically.</p>
      <form className="flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); run(1); }}>
        <input className="input flex-1 min-w-[260px]" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. PhD scholars working on cell culture in Maharashtra" aria-label="Query" />
        <button className="btn btn-red">Search</button>
        <button type="button" className="btn" onClick={async () => { try { const r = await download("/export/xlsx", body(1), "isrip.xlsx"); setMsg(`Exported ${r.rows} of ${r.total} matching records to Excel.`); } catch (e: any) { setErr(e.message); } }}>Export Excel</button>
        <button type="button" className="btn" onClick={async () => { try { await download("/export/csv", body(1), "isrip.csv"); } catch (e: any) { setErr(e.message); } }}>CSV</button>
      </form>
      <div className="flex flex-wrap gap-2 mt-2 text-xs">{EXAMPLES.map((x) => <button key={x} className="tag hover:border-neutral-900" onClick={() => { setQ(x); setTimeout(() => document.querySelector<HTMLFormElement>("form")?.requestSubmit(), 0); }}>{x}</button>)}</div>
      <details className="mt-3 card"><summary className="cursor-pointer font-semibold">Filters</summary>
        <div className="grid md:grid-cols-4 gap-3 mt-3 text-sm">
          <label>Agency<select className="input w-full" value={f.agency} onChange={(e) => setF({ ...f, agency: e.target.value })}><option value="">Any</option>{AGENCIES.map((a) => <option key={a}>{a}</option>)}</select></label>
          <label>State<select className="input w-full" value={f.states[0] || ""} onChange={(e) => setF({ ...f, states: e.target.value ? [e.target.value] : [] })}><option value="">Any</option>{STATES.map((a) => <option key={a}>{a}</option>)}</select></label>
          <label>Designation<select className="input w-full" value={f.roles[0] || ""} onChange={(e) => setF({ ...f, roles: e.target.value ? [e.target.value] : [] })}><option value="">Any</option>{Object.entries(ROLE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
          <label>Department / lab contains<input className="input w-full" value={f.unit} onChange={(e) => setF({ ...f, unit: e.target.value })} /></label>
          <label>Verification<select className="input w-full" value={f.verification} onChange={(e) => setF({ ...f, verification: e.target.value })}><option value="">Any</option><option value="A">A · officially verified</option><option value="B">B · public source</option><option value="C">C · historical / review</option></select></label>
          <label className="flex items-center gap-2 mt-6"><input type="checkbox" checked={f.include_historical} onChange={(e) => setF({ ...f, include_historical: e.target.checked })} /> Include historical records</label>
          <div className="mt-5"><button className="btn" onClick={() => run(1)}>Apply filters</button></div>
        </div>
      </details>
      <ErrorBox error={err} />
      {msg && <p className="text-sm my-2">{msg}</p>}
      {res && (
        <div className="mt-4">
          <p className="text-sm text-neutral-600 mb-2">Interpreted as: {[res.interpretation.topic && `topic “${res.interpretation.topic}”`, res.interpretation.agency, ...(res.interpretation.states || []), (res.interpretation.roles || []).map((r: string) => ROLE_LABEL[r]).join("/"), res.interpretation.pi_only && "principal investigators", res.interpretation.entity === "laboratories" && "laboratories"].filter(Boolean).join(" · ") || "all records"}
            {res.interpretation.expanded_terms?.length > 1 && <> · related terms: {res.interpretation.expanded_terms.slice(0, 8).join(", ")}</>}</p>
          {res.entity === "laboratories" ? (
            <table className="tbl"><thead><tr><th>Institution</th><th>Department / lab</th><th>State</th><th>Matching researchers</th></tr></thead>
              <tbody>{res.items.map((l: any, i: number) => <tr key={i}><td><a className="lnk" href={`/institutions/${l.institution_id}`}>{l.institution}</a></td><td>{l.unit || "–"}</td><td>{l.state}</td><td>{l.researchers}</td></tr>)}</tbody></table>
          ) : (<><ResearcherTable items={res.items} showWhy /><Pager page={page} total={res.total} size={25} onPage={run} /></>)}
        </div>
      )}
    </div>
  );
}
export default function SearchPage() { return <Suspense><SearchInner /></Suspense>; }
