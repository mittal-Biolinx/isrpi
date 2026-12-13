"use client";
import Link from "next/link";
import { GRADE, ROLE_LABEL, fmtDate } from "@/lib/api";

export function Kpi({ label, value, hint }: { label: string; value: React.ReactNode; hint?: string }) {
  return (
    <div className="border-t-4 border-neutral-900 pt-2 pb-3">
      <div className="text-3xl font-extrabold tabular-nums">{value ?? "–"}</div>
      <div className="text-sm text-neutral-600">{label}</div>
      {hint && <div className="text-xs text-neutral-500">{hint}</div>}
    </div>
  );
}

export function Bars({ rows, label, value }: { rows: any[]; label: string; value: string }) {
  const max = Math.max(1, ...rows.map((r) => r[value]));
  if (!rows.length) return <p className="text-sm text-neutral-500">No data yet.</p>;
  return (
    <div>
      {rows.map((r) => (
        <div key={r[label]} className="grid grid-cols-[minmax(0,10em)_minmax(0,1fr)_3em] gap-2 items-center py-1 border-b border-neutral-100 text-sm">
          <span className="truncate" title={r[label]}>{r[label]}</span>
          <span className="bg-neutral-100 h-3"><i className="block h-full bg-neutral-900" style={{ width: `${(r[value] / max) * 100}%` }} /></span>
          <b className="text-right tabular-nums">{r[value]}</b>
        </div>
      ))}
    </div>
  );
}

export function Grade({ g }: { g: string }) {
  const c = g === "A" ? "bg-neutral-900 text-white" : g === "B" ? "border border-neutral-900" : "border border-accent text-accent";
  return <span title={GRADE[g]} className={`inline-block px-1.5 text-xs font-bold ${c}`}>{g}</span>;
}

export function ResearcherTable({ items, showWhy }: { items: any[]; showWhy?: boolean }) {
  if (!items.length) return <p className="text-neutral-600 py-6">No matching records in the database.</p>;
  return (
    <div className="overflow-x-auto">
      <table className="tbl">
        <thead><tr><th>Name</th><th>Designation</th><th>Institution</th><th>Email / office phone</th><th>State</th><th>Specialisations</th><th>Grade</th><th>Source</th></tr></thead>
        <tbody>
          {items.map((r) => (
            <tr key={r.id}>
              <td><Link className="lnk font-semibold" href={`/researchers/${r.id}`}>{r.honorific ? r.honorific + " " : ""}{r.full_name}</Link>
                {r.is_demo && <span className="tag ml-1">demo</span>}
                {showWhy && r.why?.length > 0 && <div className="text-xs text-neutral-500">{r.why.join(" · ")}</div>}</td>
              <td>{r.designation || "–"}<div className="text-xs text-neutral-500">{ROLE_LABEL[r.role_category] || ""}</div></td>
              <td>{r.institution_id ? <Link className="hover:underline" href={`/institutions/${r.institution_id}`}>{r.institution}</Link> : "–"}<div className="text-xs text-neutral-500">{r.unit || ""}</div></td>
              <td className="text-xs break-all">{r.official_email ? <a className="lnk" href={`mailto:${r.official_email}`}>{r.official_email}</a> : "–"}<div>{r.official_phone || ""}</div></td>
              <td>{r.state || "–"}</td>
              <td>{(r.specialisations || []).slice(0, 4).map((s: string) => <span key={s} className="tag">{s}</span>)}</td>
              <td><Grade g={r.verification} /><div className="text-xs text-neutral-500">{fmtDate(r.last_verified_at)}</div></td>
              <td>{r.source_url ? <a className="lnk text-xs" href={r.source_url} target="_blank" rel="noreferrer">source</a> : "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Pager({ page, total, size, onPage }: { page: number; total: number; size: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / size));
  return (
    <div className="flex items-center gap-3 py-3 text-sm">
      <button className="btn" disabled={page <= 1} onClick={() => onPage(page - 1)}>Previous</button>
      <span>Page {page} of {pages} · {total} records</span>
      <button className="btn" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next</button>
    </div>
  );
}

export function ErrorBox({ error }: { error?: string | null }) {
  if (!error) return null;
  return <div className="border border-accent text-accent p-3 my-3 text-sm">{error}</div>;
}
