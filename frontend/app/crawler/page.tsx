"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, downloadGet, fmtDate, getUser } from "@/lib/api";
import { ErrorBox } from "@/components/ui";

export default function Crawler() {
  const [targets, setTargets] = useState<any[]>([]);
  const [runs, setRuns] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [q, setQ] = useState("");
  const [imp, setImp] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [djobs, setDjobs] = useState<any[]>([]);
  const loadD = () => api("/department-finder").then(setDjobs).catch(() => {});
  useEffect(() => { if (!can) return; loadD(); const t = setInterval(loadD, 10000); return () => clearInterval(t); }, []);
  const startFind = async (files: FileList | null) => {
    if (!files?.length) return;
    for (const f of Array.from(files)) {
      const fd = new FormData(); fd.append("file", f);
      try { await api("/department-finder", { method: "POST", body: fd }); } catch (e: any) { setErr(`${f.name}: ${e.message}`); }
    }
    setMsg("Started. The app is visiting each website; this takes a few minutes per institute."); loadD();
  };
  const upload = async (files: FileList | null) => {
    if (!files?.length) return;
    setBusy(true); setErr(""); const out: any[] = [];
    for (const f of Array.from(files)) {
      const fd = new FormData(); fd.append("file", f);
      try { out.push(await api("/institutions/import", { method: "POST", body: fd })); }
      catch (e: any) { out.push({ file: f.name, ok: false, error: e.message }); }
    }
    setImp(out); setBusy(false); load();
  };
  const user = getUser();
  const can = user?.permissions.includes("crawl");
  const load = () => { api("/crawl/targets").then(setTargets).catch((e) => setErr(e.message)); api("/crawl/runs?limit=30").then(setRuns).catch(() => {}); };
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t); }, []);
  const shown = targets.filter((t) => !q || (t.institution + t.start_url).toLowerCase().includes(q.toLowerCase()));
  return (
    <div>
      <h1 className="page">Crawler management</h1>
      <p className="sub">Registered websites, schedules and runs. The crawler obeys robots.txt, waits between requests, and never bypasses logins, CAPTCHAs or bot protection.</p>
      <ErrorBox error={err} />{msg && <p className="text-sm mb-2">{msg}</p>}
      {can && <section className="mb-8"><h2 className="font-bold mb-2">Find department pages</h2>
        <p className="text-sm mb-2">Upload a batch file (ISRIP_batch_###.xlsx). The app visits each institute's website (following robots.txt and waiting between pages), finds its departments and their people pages, and gives you back the same file with a row per department (green cells). Check it, correct it if needed, then import it below. Allow about 2 to 4 minutes per institute.</p>
        <input type="file" accept=".xlsx" multiple onChange={(e) => { startFind(e.target.files); e.target.value = ""; }} />
        {djobs.length > 0 && <table className="tbl mt-2"><thead><tr><th>File</th><th>Progress</th><th></th></tr></thead><tbody>
          {djobs.map((j) => <tr key={j.id}><td>{j.file}</td>
            <td className="text-sm">{j.status === "failed" ? <span className="text-accent">failed: {j.error}</span> : j.status === "cancelled" ? "cancelled" : j.ready ? (j.stopped ? `stopped after ${j.done} of ${j.total}` : `done (${j.total} institutes)`) : j.status === "queued" ? "waiting to start" : `${j.done} of ${j.total ?? "?"} institutes${j.current ? ` (now: ${j.current})` : ""}`}</td>
            <td>{j.ready ? <button className="btn" onClick={() => downloadGet(`/department-finder/${j.id}/download`, "with_departments.xlsx").catch((e) => setErr(e.message))}>Download</button>
              : (j.status === "queued" || j.status === "running") && <button className="btn" onClick={async () => { await api(`/department-finder/${j.id}/stop`, { method: "POST" }); loadD(); }}>Stop</button>}</td></tr>)}
        </tbody></table>}
      </section>}
      {can && <section className="mb-8"><h2 className="font-bold mb-2">Import institution list</h2>
        <p className="text-sm mb-2">Upload the filled-in Excel batches (ISRIP_batch_###.xlsx). Each link in the yellow column becomes a starting page for that institution. Nothing starts crawling until you press Run.</p>
        <input type="file" accept=".xlsx" multiple disabled={busy} onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
        {busy && <p className="text-sm mt-2">Importing…</p>}
        {imp && imp.map((r: any, i: number) => <div key={i} className="text-sm mt-2 border rounded p-2">
          <b>{r.file}</b>: {r.ok === false ? <span className="text-accent">{r.error}</span> :
            <>{r.rows_with_links} of {r.rows_read} rows had links; {r.institutions_created} new institutions, {r.institutions_matched} already in the app; {r.pages_added} researcher pages added ({r.pages_already_known} were already known).</>}
          {r.problems?.length > 0 && <ul className="list-disc ml-5 text-xs mt-1">{r.problems.slice(0, 30).map((p: string, j: number) => <li key={j}>{p}</li>)}{r.problems.length > 30 && <li>…and {r.problems.length - 30} more</li>}</ul>}
        </div>)}
      </section>}
      <section className="mb-8"><h2 className="font-bold mb-2">Recent runs</h2>
        <div className="overflow-x-auto"><table className="tbl"><thead><tr><th>Run</th><th>Institution</th><th>Status</th><th>Started</th><th>Pages fetched / unchanged / blocked / failed</th><th>Profiles seen</th><th>New / updated people</th><th>Duplicates</th></tr></thead>
          <tbody>{runs.map((r) => <tr key={r.id}><td><Link className="lnk" href={`/crawler/runs/${r.id}`}>#{r.id}</Link></td><td>{r.institution}</td><td>{r.status === "cancel_requested" ? "stopping…" : r.status}{r.error && <div className="text-xs text-accent">{r.error}</div>}
              {can && (r.status === "queued" || r.status === "running") && <button className="btn text-xs mt-1 block" onClick={async () => { try { await api(`/crawl/runs/${r.id}/cancel`, { method: "POST" }); setMsg(`Run #${r.id} ${r.status === "queued" ? "cancelled" : "will stop after the current page"}.`); } catch (e: any) { setErr(e.message); } load(); }}>Cancel</button>}</td><td>{fmtDate(r.started_at)}</td>
            <td className="tabular-nums">{r.pages_fetched} / {r.pages_unchanged} / {r.pages_blocked} / {r.pages_failed}</td><td>{r.profiles_found}</td><td>{r.researchers_created} / {r.researchers_updated}</td><td>{r.duplicates_flagged}</td></tr>)}</tbody></table>
          {runs.length === 0 && <p className="text-neutral-600 py-3">No runs yet.</p>}</div></section>
      <section><h2 className="font-bold mb-2">Registered websites ({targets.length})</h2>
        <input className="input mb-2 w-full max-w-md" placeholder="Filter" onChange={(e) => setQ(e.target.value)} />
        <div className="overflow-x-auto"><table className="tbl"><thead><tr><th>Institution</th><th>Start URL</th><th>Schedule</th><th>Limits</th><th>Last / next run</th><th></th></tr></thead>
          <tbody>{shown.map((t) => <tr key={t.id}><td><Link className="lnk" href={`/institutions/${t.institution_id}`}>{t.institution}</Link>{t.access_note && <div className="text-xs text-accent">{t.access_note}</div>}</td>
            <td className="break-all text-xs">{t.start_url}{t.seed_urls?.length > 0 && <div className="text-neutral-500">+ {t.seed_urls.join(", ")}</div>}</td>
            <td>{can ? <select className="input text-sm" value={t.schedule} onChange={async (e) => { await api(`/crawl/targets/${t.id}`, { method: "PATCH", json: { schedule: e.target.value } }); load(); }}>{["manual", "daily", "weekly", "monthly"].map((s) => <option key={s}>{s}</option>)}</select> : t.schedule}<div className="text-xs">{t.active ? "active" : "paused"}</div></td>
            <td className="text-xs">{t.max_pages} pages, depth {t.max_depth}</td><td className="text-xs">{fmtDate(t.last_run_at)} / {fmtDate(t.next_run_at)}</td>
            <td>{can && <div className="flex gap-1"><button className="btn" onClick={async () => { const r = await api(`/crawl/targets/${t.id}/run`, { method: "POST" }); setMsg(r.already ? `${t.institution} already has run #${r.run_id} ${r.status}; not queued again.` : `Run #${r.run_id} queued for ${t.institution}.`); load(); }}>Run</button>
              <button className="btn" onClick={async () => { await api(`/crawl/targets/${t.id}`, { method: "PATCH", json: { active: !t.active } }); load(); }}>{t.active ? "Pause" : "Resume"}</button></div>}</td></tr>)}</tbody></table></div></section>
    </div>
  );
}
