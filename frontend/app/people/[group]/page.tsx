"use client";
import { use, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { ErrorBox, Pager, ResearcherTable } from "@/components/ui";

const GROUPS: Record<string, { title: string; q: string }> = {
  scientists: { title: "Scientists", q: "role=permanent_scientist,principal_scientist,project_scientist,research_officer,research_director" },
  faculty: { title: "Professors and faculty", q: "role=professor,associate_professor,assistant_professor" },
  pis: { title: "Principal investigators and lab heads", q: "pi=true" },
};

export default function People({ params }: { params: Promise<{ group: string }> }) {
  const { group } = use(params);
  const g = GROUPS[group] || GROUPS.scientists;
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api(`/researchers?${g.q}&status=current&page=${page}&size=25${q ? `&q=${encodeURIComponent(q)}` : ""}`).then(setD).catch((e) => setErr(e.message)); }, [g.q, page, q]);
  return (
    <div>
      <h1 className="page">{g.title}</h1>
      <p className="sub">Current records only. Historical records are in the directory with “include historical”.</p>
      <input className="input w-full max-w-md mb-3" placeholder="Filter by name or research interest" onChange={(e) => { setPage(1); setQ(e.target.value); }} />
      <ErrorBox error={err} />
      {d && <><ResearcherTable items={d.items} /><Pager page={page} total={d.total} size={25} onPage={setPage} /></>}
    </div>
  );
}
