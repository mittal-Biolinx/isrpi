"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, getUser } from "@/lib/api";
import { ErrorBox } from "@/components/ui";

export default function Specialisations() {
  const [t, setT] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const user = getUser();
  const load = () => api("/taxonomy").then(setT).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);
  return (
    <div>
      <h1 className="page">Research specialisations</h1>
      <p className="sub">The hierarchical taxonomy. Synonyms are used both to classify researchers and to expand searches. Counts are researchers classified under each node.</p>
      <ErrorBox error={err} />
      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
        {t.map((n) => (
          <div key={n.id} className="card">
            <div className="flex justify-between"><Link className="font-bold lnk" href={`/search?q=${encodeURIComponent(n.name)}`}>{n.name}</Link><b className="tabular-nums">{n.researchers}</b></div>
            <ul className="mt-2 text-sm">{n.children.map((c: any) => <li key={c.id} className="flex justify-between border-b border-neutral-100 py-0.5"><Link className="hover:underline" href={`/search?q=${encodeURIComponent(c.name)}`} title={(c.synonyms || []).join(", ")}>{c.name}</Link><span className="tabular-nums text-neutral-600">{c.researchers}</span></li>)}</ul>
            {user?.permissions.includes("curate") && <form className="mt-2 flex gap-1" onSubmit={async (e) => { e.preventDefault(); const f = new FormData(e.currentTarget); await api("/taxonomy", { method: "POST", json: { name: f.get("name"), parent_id: n.id, synonyms: String(f.get("syn") || "").split(",").map((s) => s.trim()).filter(Boolean) } }); (e.target as HTMLFormElement).reset(); load(); }}>
              <input name="name" required className="input flex-1 text-sm" placeholder="Add subcategory" /><input name="syn" className="input flex-1 text-sm" placeholder="synonyms, comma separated" /><button className="btn">Add</button></form>}
          </div>))}
      </div>
    </div>
  );
}
