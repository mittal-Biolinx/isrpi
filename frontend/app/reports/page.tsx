"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, fmtDate, getUser } from "@/lib/api";
import { ErrorBox, Kpi } from "@/components/ui";

export default function Reports() {
  const [days, setDays] = useState(30);
  const [rep, setRep] = useState<any>(null);
  const [exp, setExp] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const admin = getUser()?.permissions.includes("admin");
  useEffect(() => { api(`/reports/updates?days=${days}`).then(setRep).catch((e) => setErr(e.message)); }, [days]);
  useEffect(() => { if (admin) api("/exports").then(setExp).catch(() => {}); }, [admin]);
  return (
    <div>
      <h1 className="page">Update reports</h1>
      <p className="sub">What changed in the directory, counted from crawl runs and review records.</p>
      <ErrorBox error={err} />
      <select className="input mb-4" value={days} onChange={(e) => setDays(Number(e.target.value))}>{[7, 30, 90, 365].map((d) => <option key={d} value={d}>Last {d} days</option>)}</select>
      {rep && (<>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-x-6 mb-6"><Kpi label="Crawl runs finished" value={rep.runs.length} /><Kpi label="New researchers" value={rep.new_researchers} /><Kpi label="Updated researchers" value={rep.updated_researchers} /><Kpi label="Items sent to review" value={rep.review_items} /></div>
        <table className="tbl"><thead><tr><th>Run</th><th>Institution</th><th>Finished</th><th>New</th><th>Updated</th><th>Designation changes</th><th>Not seen</th><th>Blocked</th></tr></thead>
          <tbody>{rep.runs.map((r: any) => <tr key={r.id}><td><Link className="lnk" href={`/crawler/runs/${r.id}`}>#{r.id}</Link></td><td>{r.institution}</td><td>{fmtDate(r.finished_at)}</td><td>{r.researchers_created}</td><td>{r.researchers_updated}</td><td>{r.report?.designation_changes ?? 0}</td><td>{r.report?.not_seen?.length ?? 0}</td><td>{r.pages_blocked}</td></tr>)}</tbody></table>
        {rep.runs.length === 0 && <p className="text-neutral-600 py-3">No finished runs in this period.</p>}</>)}
      {admin && <section className="mt-8"><h2 className="font-bold mb-2">Export history</h2>
        <table className="tbl"><thead><tr><th>When</th><th>User</th><th>Layer</th><th>Format</th><th>Rows</th><th>Filters</th></tr></thead>
          <tbody>{exp.map((e) => <tr key={e.id}><td>{fmtDate(e.at)}</td><td>#{e.user_id}</td><td>{e.layer}</td><td>{e.fmt}</td><td>{e.rows}</td><td className="text-xs break-all">{JSON.stringify(e.filters)}</td></tr>)}</tbody></table></section>}
    </div>
  );
}
