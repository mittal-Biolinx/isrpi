"use client";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import { api, fmtDate, getUser, GRADE, ROLE_LABEL } from "@/lib/api";
import { ErrorBox, Grade } from "@/components/ui";

export default function Researcher({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [r, setR] = useState<any>(null);
  const [err, setErr] = useState("");
  const user = getUser();
  const load = () => api(`/researchers/${id}`).then(setR).catch((e) => setErr(e.message));
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [id]);
  if (err) return <ErrorBox error={err} />;
  if (!r) return <p>Loading…</p>;
  const canCurate = user?.permissions.includes("curate");
  return (
    <div className="max-w-5xl">
      <p className="text-sm"><Link className="lnk" href="/search">← Directory</Link></p>
      <h1 className="page mt-2">{r.honorific} {r.full_name} {r.is_demo && <span className="tag">demo</span>}</h1>
      <p className="sub">{r.designation || "Designation not published"} · {r.institution || "–"}{r.unit ? ` · ${r.unit}` : ""}</p>
      <div className="flex flex-wrap gap-4 text-sm mb-4">
        <span><Grade g={r.verification} /> {GRADE[r.verification]}</span>
        <span>Confidence {Math.round(r.confidence * 100)}%</span>
        <span>Status: {r.record_status}</span>
        <span>Last verified {fmtDate(r.last_verified_at)}</span>
      </div>
      {canCurate && (
        <div className="flex gap-2 mb-5">
          {r.verification !== "A" && <button className="btn" onClick={() => api(`/researchers/${id}`, { method: "PATCH", json: { verification: "A" } }).then(load)}>Mark officially verified (A)</button>}
          {r.record_status !== "historical" && <button className="btn" onClick={() => api(`/researchers/${id}`, { method: "PATCH", json: { record_status: "historical", verification: "C" } }).then(load)}>Mark historical</button>}
        </div>
      )}
      <div className="grid md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)] gap-6">
        <div>
          <section className="mb-6"><h2 className="font-bold text-lg mb-1">Research interests</h2>
            <p>{r.research_interests || <span className="text-neutral-500">Not published on the source page.</span>}</p></section>
          <section className="mb-6"><h2 className="font-bold text-lg mb-2">Specialisations</h2>
            {r.specialisation_detail.length ? r.specialisation_detail.map((s: any) => (
              <div key={s.name} className="border-b border-neutral-100 py-1 text-sm"><b>{s.name}</b> <span className="text-neutral-500">({Math.round(s.score * 100)}%)</span><div className="text-neutral-600 text-xs">{s.reasoning}</div></div>
            )) : <p className="text-neutral-500 text-sm">Not classified yet.</p>}</section>
          <section className="mb-6"><h2 className="font-bold text-lg mb-2">Affiliations and evidence</h2>
            {r.affiliations.map((a: any) => (
              <div key={a.id} className={`card mb-2 ${a.is_current ? "" : "opacity-70"}`}>
                <div className="font-semibold">{a.designation || "–"} <span className="tag">{ROLE_LABEL[a.role_category]}</span>{a.is_pi && <span className="tag">PI</span>}{a.is_current ? <span className="tag">current</span> : <span className="tag">past</span>}</div>
                <div><Link className="lnk" href={`/institutions/${a.institution_id}`}>{a.institution}</Link>{a.unit ? ` · ${a.unit}` : ""}</div>
                <div className="text-xs text-neutral-500">Seen {fmtDate(a.last_seen_at)}{a.valid_to ? ` · ended ${fmtDate(a.valid_to)}` : ""}</div>
                {a.evidence && <div className="text-xs mt-2 bg-neutral-50 p-2"><a className="lnk" href={a.evidence.url} target="_blank" rel="noreferrer">{a.evidence.url}</a> · {a.evidence.method} · collected {fmtDate(a.evidence.collected_at)}<div className="text-neutral-600 mt-1 line-clamp-3">“{a.evidence.snippet}”</div></div>}
              </div>))}</section>
          {(r.phd.length > 0 || r.supervises.length > 0) && (
            <section className="mb-6"><h2 className="font-bold text-lg mb-2">PhD</h2>
              {r.phd.map((p: any) => <div key={p.id} className="text-sm border-b py-1">Scholar at {p.institution} · {p.status} · supervisor {p.supervisor_id ? <Link className="lnk" href={`/researchers/${p.supervisor_id}`}>{p.supervisor_name}</Link> : (p.supervisor_name || "–")} · topic: {p.topic || "–"} {p.registration_year ? `· registered ${p.registration_year}` : ""}</div>)}
              {r.supervises.map((p: any) => <div key={p.id} className="text-sm border-b py-1">Supervises <Link className="lnk" href={`/researchers/${p.scholar_id}`}>{p.scholar}</Link> · {p.topic || "–"} · {p.status}</div>)}
            </section>)}
        </div>
        <aside className="text-sm">
          <div className="card mb-3"><h3 className="font-bold mb-2">Identifiers and public contact</h3>
            <dl className="grid grid-cols-[7em_minmax(0,1fr)] gap-y-1">
              <dt className="text-neutral-500">ORCID</dt><dd>{r.orcid ? <a className="lnk" href={`https://orcid.org/${r.orcid}`} target="_blank" rel="noreferrer">{r.orcid}</a> : "–"}</dd>
              <dt className="text-neutral-500">Scholar</dt><dd>{r.scholar_url ? <a className="lnk" href={r.scholar_url} target="_blank" rel="noreferrer">profile</a> : "–"}</dd>
              <dt className="text-neutral-500">Profile</dt><dd className="break-all">{r.profile_url ? <a className="lnk" href={r.profile_url} target="_blank" rel="noreferrer">{r.profile_url}</a> : "–"}</dd>
              <dt className="text-neutral-500">Official email</dt><dd className="break-all">{r.official_email || "–"}</dd>
              <dt className="text-neutral-500">Office phone</dt><dd>{r.official_phone ? <>{r.official_phone}<div className="text-xs text-neutral-500">As published on the source page{/^\s*(\+|0)/.test(r.official_phone) ? "" : " (area code not shown there)"}</div></> : "–"}</dd>
              <dt className="text-neutral-500">Qualification</dt><dd>{r.highest_qualification || "–"}</dd>
              <dt className="text-neutral-500">Name variants</dt><dd>{(r.name_variants || []).join("; ")}</dd>
            </dl></div>
          <p className="text-xs text-neutral-500">Only professional information published by the institution is shown. Is something wrong? <a className="lnk" href={`/correction?researcher=${r.id}`}>Request a correction or removal</a>.</p>
        </aside>
      </div>
    </div>
  );
}
