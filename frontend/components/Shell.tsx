"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { getUser, logout, type User } from "@/lib/api";

const NAV: { href: string; label: string; perm?: string }[] = [
  { href: "/", label: "Dashboard" },
  { href: "/search", label: "Researcher directory" },
  { href: "/phd", label: "PhD scholars" },
  { href: "/people/scientists", label: "Scientists" },
  { href: "/people/faculty", label: "Professors & faculty" },
  { href: "/people/pis", label: "Principal investigators" },
  { href: "/institutions", label: "Institutions" },
  { href: "/units/department", label: "Departments" },
  { href: "/units/laboratory", label: "Laboratories" },
  { href: "/specialisations", label: "Research specialisations" },
  { href: "/publications", label: "Publications" },
  { href: "/commercial", label: "Commercial intelligence", perm: "commercial" },
  { href: "/sources", label: "Data sources" },
  { href: "/crawler", label: "Crawler management" },
  { href: "/verification", label: "Data verification" },
  { href: "/reports", label: "Reports" },
  { href: "/admin", label: "Administration", perm: "admin" },
];

export default function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [open, setOpen] = useState(false);
  const bare = path === "/login" || path.startsWith("/correction");

  useEffect(() => {
    const u = getUser();
    if (!u && !bare) router.replace("/login");
    setUser(u);
  }, [path, bare, router]);

  if (bare) return <>{children}</>;
  if (!user) return null;
  const items = NAV.filter((n) => !n.perm || user.permissions.includes(n.perm));
  return (
    <div className="min-h-screen md:grid md:grid-cols-[240px_minmax(0,1fr)]">
      <aside className={`${open ? "block" : "hidden"} md:block border-r border-neutral-200 bg-neutral-50`}>
        <div className="border-t-8 border-accent px-4 py-4">
          <div className="text-xl font-extrabold leading-tight">ISRIP</div>
          <div className="text-xs text-neutral-600">India Scientific Research Intelligence Platform</div>
        </div>
        <nav className="pb-6">
          {items.map((n) => {
            const active = n.href === "/" ? path === "/" : path.startsWith(n.href);
            return (
              <Link key={n.href} href={n.href} onClick={() => setOpen(false)}
                className={`block px-4 py-2 text-sm ${active ? "bg-neutral-900 text-white font-semibold" : "hover:bg-neutral-200"} ${n.perm === "commercial" ? "border-t border-neutral-300 mt-2" : ""}`}>
                {n.label}
              </Link>
            );
          })}
        </nav>
      </aside>
      <div className="min-w-0">
        <header className="flex items-center gap-3 border-b border-neutral-200 px-4 py-2">
          <button className="btn md:hidden" onClick={() => setOpen(!open)} aria-label="Menu">Menu</button>
          <form className="flex-1 max-w-xl" onSubmit={(e) => { e.preventDefault(); const q = new FormData(e.currentTarget).get("q"); router.push(`/search?q=${encodeURIComponent(String(q || ""))}`); }}>
            <input name="q" className="input w-full" placeholder="Ask in plain English, e.g. scientists working on monoclonal antibodies" aria-label="Search" />
          </form>
          <div className="text-sm text-right hidden sm:block">
            <div className="font-semibold">{user.name || user.email}</div>
            <div className="text-neutral-500">{user.role}</div>
          </div>
          <button className="btn" onClick={logout}>Sign out</button>
        </header>
        <main className="p-4 md:p-6 max-w-[1400px]">{children}</main>
      </div>
    </div>
  );
}
