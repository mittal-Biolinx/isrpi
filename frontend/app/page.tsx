"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Bars, ErrorBox, Kpi, ResearcherTable } from "@/components/ui";

export default function Dashboard() {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api("/dashboard").then(setD).catch((e) => setErr(e.message)); }, []);
  if (err) return <ErrorBox error={err} />;
  if (!d) return <p>Loading…</p>;
  const pct = d.crawler_success_rate == null ? "–" : `${Math.round(d.crawler_success_rate * 100)}%`;
  return (
    <div>
      <h1 className="page">Dashboard</h1>
      <p className="sub">Every figure is counted live from the database.{d.demo_records ? ` Includes ${d.demo_records} demonstration records.` : ""}</p>
      <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7 gap-x-6">
        <Kpi label="Researchers discovered" value={d.researchers_total} hint={`${d.researchers_current} current`} />
        <Kpi label="Officially verified (A)" value={d.researchers_verified_A} hint={`B ${d.researchers_B} · C ${d.researchers_C}`} />
        <Kpi label="Institutions" value={d.institutions} hint={`${d.institutions_crawled} crawled`} />
        <Kpi label="Departments" value={d.departments} />
        <Kpi label="Laboratories" value={d.laboratories} />
        <Kpi label="PhD scholars" value={d.phd_scholars} hint={`${d.phd_current} current`} />
        <Kpi label="Scientists" value={d.scientists} />
        <Kpi label="Faculty" value={d.faculty} />
        <Kpi label="Principal investigators" value={d.principal_investigators} />
        <Kpi label="Awaiting review" value={<Link className="lnk" href="/verification">{d.awaiting_review}</Link>} />
        <Kpi label="Duplicate pairs pending" value={d.duplicates_pending} />
        <Kpi label="Crawler success rate" value={pct} hint={`${d.crawl_runs} runs`} />
      </div>
      <div className="grid md:grid-cols-3 gap-6 mt-6">
        <section className="card"><h2 className="font-bold mb-2">Researchers by state</h2><Bars rows={d.by_state.slice(0, 15)} label="state" value="count" /></section>
        <section className="card"><h2 className="font-bold mb-2">Researchers by agency</h2><Bars rows={d.by_agency.slice(0, 15)} label="agency" value="count" /></section>
        <section className="card"><h2 className="font-bold mb-2">By research discipline</h2><Bars rows={d.by_discipline.slice(0, 15)} label="discipline" value="count" /></section>
      </div>
      <section className="mt-6"><h2 className="font-bold mb-2">Recently updated records</h2><ResearcherTable items={d.recent} /></section>
    </div>
  );
}
