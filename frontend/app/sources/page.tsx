"use client";
import { useEffect, useState } from "react";
import { api, fmtDate } from "@/lib/api";
import { ErrorBox } from "@/components/ui";

export default function Sources() {
  const [rows, setRows] = useState<any[]>([]);
  const [err, setErr] = useState("");
  useEffect(() => { api("/sources").then(setRows).catch((e) => setErr(e.message)); }, []);
  return (
    <div>
      <h1 className="page">Source management</h1>
      <p className="sub">Every external data source, its access method, licence and whether Biolinx may use it commercially. Record counts are only shown where the source itself publishes them.</p>
      <ErrorBox error={err} />
      <div className="space-y-3">{rows.map((s) => (
        <div key={s.id} className="card text-sm">
          <div className="flex flex-wrap justify-between gap-2"><div><a className="lnk font-semibold" href={s.url} target="_blank" rel="noreferrer">{s.name}</a> <span className="text-neutral-500">· {s.organisation}</span></div>
            <div className="flex gap-1"><span className="tag">{s.status}</span><span className={`tag ${s.commercial_use_allowed ? "" : "!border-accent !text-accent"}`}>{s.commercial_use_allowed ? "Commercial use OK" : "Not for commercial layer"}</span></div></div>
          <div className="grid md:grid-cols-2 gap-x-6 gap-y-1 mt-2">
            <div><b>Data:</b> {s.data}</div><div><b>Access:</b> {s.access}</div><div><b>API:</b> {s.api}</div><div><b>Bulk:</b> {s.bulk}</div>
            <div><b>Licence:</b> {s.license}</div><div><b>Restrictions:</b> {s.crawl_restrictions}</div><div><b>Updates:</b> {s.update_frequency}</div>
            <div><b>Records:</b> {s.record_count ?? "not published"}{s.count_note ? ` (${s.count_note})` : ""}</div></div>
          <div className="text-xs text-neutral-500 mt-2">Evidence: {s.evidence} · checked {fmtDate(s.checked_on)}</div></div>))}</div>
    </div>
  );
}
