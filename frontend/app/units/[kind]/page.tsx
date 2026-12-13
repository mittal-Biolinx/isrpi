"use client";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { ErrorBox, Pager } from "@/components/ui";

export default function Units({ params }: { params: Promise<{ kind: string }> }) {
  const { kind } = use(params);
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api(`/units?kind=${kind}&page=${page}&size=50${q ? `&q=${encodeURIComponent(q)}` : ""}`).then(setD).catch((e) => setErr(e.message)); }, [kind, page, q]);
  const title = kind === "laboratory" ? "Laboratories" : "Departments";
  return (
    <div>
      <h1 className="page">{title}</h1>
      <p className="sub">Discovered from official institution pages. To find labs by research topic, ask the directory, e.g. “laboratories working on chromatography”.</p>
      <input className="input mb-3 w-full max-w-md" placeholder="Filter by name" onChange={(e) => { setPage(1); setQ(e.target.value); }} />
      <ErrorBox error={err} />
      {d && (<><table className="tbl"><thead><tr><th>Name</th><th>Institution</th><th>State</th><th>Researchers</th></tr></thead>
        <tbody>{d.items.map((u: any) => <tr key={u.id}><td>{u.url ? <a className="lnk" href={u.url} target="_blank" rel="noreferrer">{u.name}</a> : u.name}</td><td><Link className="lnk" href={`/institutions/${u.institution_id}`}>{u.institution}</Link></td><td>{u.state}</td><td>{u.researchers}</td></tr>)}</tbody></table>
        {d.items.length === 0 && <p className="text-neutral-600 py-4">None discovered yet.</p>}
        <Pager page={page} total={d.total} size={50} onPage={setPage} /></>)}
    </div>
  );
}
