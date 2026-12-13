"use client";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";

function Form() {
  const sp = useSearchParams();
  const rid = sp.get("researcher");
  const [f, setF] = useState({ kind: "correction", requester_name: "", requester_email: "", message: "" });
  const [done, setDone] = useState<string>("");
  const [err, setErr] = useState("");
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setErr("");
    const r = await fetch("/api/public/corrections", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...f, researcher_id: rid ? Number(rid) : null }) });
    const d = await r.json().catch(() => ({}));
    if (r.ok) setDone(`Request #${d.id} received. A curator will review it.`); else setErr(typeof d.detail === "string" ? d.detail : "Please check the form and try again.");
  };
  if (done) return <p className="card">{done}</p>;
  return (
    <form onSubmit={submit} className="space-y-3 max-w-xl">
      {rid && <p className="text-sm">About record #{rid}.</p>}
      <select className="input w-full" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>
        <option value="correction">Correct something in my record</option><option value="removal">Remove my record</option><option value="source_review">Question about a data source</option></select>
      <input className="input w-full" placeholder="Your name" required minLength={2} value={f.requester_name} onChange={(e) => setF({ ...f, requester_name: e.target.value })} />
      <input className="input w-full" type="email" placeholder="Your email (only used to reply to this request)" required value={f.requester_email} onChange={(e) => setF({ ...f, requester_email: e.target.value })} />
      <textarea className="input w-full h-32" placeholder="What should change?" required minLength={5} value={f.message} onChange={(e) => setF({ ...f, message: e.target.value })} />
      {err && <p className="text-accent text-sm">{err}</p>}
      <button className="btn">Send request</button>
    </form>
  );
}

export default function Correction() {
  return (
    <div className="max-w-3xl mx-auto p-6">
      <h1 className="page">Request a correction or removal</h1>
      <p className="sub">ISRIP lists researchers using information published on official institutional websites. If your record is wrong, or you want it removed, tell us here. Removal requests hide the record everywhere, including exports.</p>
      <Suspense><Form /></Suspense>
    </div>
  );
}
