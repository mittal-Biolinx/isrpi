"""Render docs/BLUEPRINT.md + seed data into one self-contained HTML page (docs/blueprint.html)."""
import html
import json
import re
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
md = (ROOT / "docs" / "BLUEPRINT.md").read_text()
pilot = json.loads((ROOT / "data" / "seed" / "pilot_institutions.json").read_text())
sources = json.loads((ROOT / "data" / "seed" / "data_sources.json").read_text())

# drop the H1 + intro (hero replaces it)
body_md = md.split("\n---\n", 1)[1]
body = markdown.markdown(body_md, extensions=["tables", "fenced_code"])
# add ids to h2 for nav
nav = []


def h2(m):
    title = re.sub("<.*?>", "", m.group(1))
    sid = "s-" + title.split(".")[0].strip().lower()
    nav.append((sid, title))
    return f'<h2 id="{sid}">{m.group(1)}</h2>'


body = re.sub(r"<h2>(.*?)</h2>", h2, body)
body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")

groups = {}
for r in pilot:
    groups[r["parent"]] = groups.get(r["parent"], 0) + 1
bars = "".join(
    f'<div class="bar"><span class="bl">{html.escape(k)}</span><span class="bt"><i style="width:{v / max(groups.values()) * 100:.0f}%"></i></span><b>{v}</b></div>'
    for k, v in sorted(groups.items(), key=lambda x: -x[1]))
states = len({r["state"] for r in pilot})
data_json = json.dumps([{k: r[k] for k in ("rank", "short", "name", "parent", "city", "state", "website", "evidence", "people_page", "focus", "access_note")} for r in pilot]).replace("</", "<\\/")

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ISRIP technical blueprint</title>
<meta name="claude:search" content="Technical blueprint for a national platform mapping India's scientific researchers, institutions and laboratories, with a separate commercial intelligence layer. Readers scan the requirements, architecture, data model, data-source licences, a filterable list of 100 pilot institutions, costs, timeline and risk register. Plain white page with black type and red accents, like a timetable or specification sheet.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@100..125,400..800&display=swap" rel="stylesheet">
<style>
:root{{color-scheme:light dark;--bg:light-dark(#fff,#0e0e0e);--ink:light-dark(#111,#eee);--mut:light-dark(#555,#aaa);--line:light-dark(#ddd,#333);--red:#e4002b;--soft:light-dark(#f4f4f4,#1a1a1a)}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Archivo,system-ui,sans-serif;overflow-x:clip}}
pre,.scroll{{overflow-x:auto}}code{{overflow-wrap:anywhere}}html{{scroll-padding-top:72px}}
.wrap{{max-width:1240px;margin:0 auto;padding:0 20px}}
header.hero{{border-top:10px solid var(--red);padding:36px 0 28px;border-bottom:2px solid var(--ink)}}
.hero h1{{font-size:clamp(32px,5vw,52px);line-height:1.05;margin:0 0 14px;font-weight:800;font-stretch:112%}}
.hero p.lead{{font-size:18px;max-width:68ch;margin:0 0 22px}}
.grid{{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:32px;align-items:start}}
@media(max-width:860px){{.grid{{grid-template-columns:minmax(0,1fr)}}}}
.figs{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0;border-top:2px solid var(--ink)}}
.fig{{padding:12px 0;border-bottom:1px solid var(--line)}}.fig b{{display:block;font-size:44px;line-height:1;font-weight:800;font-stretch:112%}}.fig span{{color:var(--mut);font-size:14px}}
.ask{{background:var(--red);color:#fff;padding:18px 20px;margin-top:20px}}.ask h3{{margin:0 0 6px;font-size:18px}}.ask p{{margin:0}}
.bars h3{{margin:0 0 10px;font-size:15px}}.bar{{display:grid;grid-template-columns:minmax(0,11em) minmax(0,1fr) 2.5em;gap:10px;align-items:center;padding:5px 0;border-bottom:1px solid var(--line);font-size:14px}}
.bt{{background:var(--soft);height:14px}}.bt i{{display:block;height:100%;background:var(--ink)}}.bar b{{text-align:right}}
nav.toc{{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);z-index:5}}
nav.toc .scroll{{display:flex;gap:4px;white-space:nowrap;padding:8px 0}}nav.toc a{{flex:none;color:var(--ink);text-decoration:none;padding:6px 10px;font-size:14px;border:1px solid var(--line)}}nav.toc a:hover,nav.toc a:focus-visible{{border-color:var(--red);outline:none}}
@media(max-width:900px){{nav.toc{{position:static}}}}
main h2{{font-size:30px;line-height:1.1;margin:48px 0 12px;padding-top:14px;border-top:4px solid var(--ink);font-stretch:112%}}
main h3{{font-size:19px;margin:24px 0 8px}}main p,main li{{max-width:75ch}}
table{{border-collapse:collapse;width:100%;font-size:14px;margin:10px 0}}th,td{{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}}th{{border-bottom:2px solid var(--ink)}}
pre{{background:var(--soft);padding:14px;font-size:12.5px;line-height:1.45}}
a{{color:var(--red)}}strong{{font-weight:700}}
.pilot input,.pilot select{{font:inherit;font-size:16px;padding:9px 10px;border:1px solid var(--ink);background:var(--bg);color:var(--ink);min-height:44px}}
.pilot .ctl{{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}}.pilot .ctl input{{flex:1 1 220px}}
.note{{color:var(--mut);font-size:14px}}
footer{{margin:60px 0 40px;padding-top:14px;border-top:2px solid var(--ink);color:var(--mut);font-size:14px}}
@media(max-width:600px){{table{{font-size:13px}}.stack thead{{display:none}}.stack tr{{display:grid;padding-block:10px}}.stack td{{display:flow-root;border:0;padding:3px 0;padding-inline-start:8em;text-align:start}}.stack td::before{{content:attr(data-l);float:inline-start;width:7.5em;margin-inline-start:-8em;white-space:normal;color:var(--mut)}}.stack td:empty{{display:none}}}}
</style><script>new MutationObserver(()=>{{for(const c of document.querySelectorAll('.stack td:not([data-l])')){{let i=0,p=c;while(p=p.previousElementSibling)i+=p.colSpan;c.dataset.l=c.closest('table').rows[0].cells[i]?.textContent||''}}}}).observe(document,{{childList:true,subtree:true}})</script></head>
<body>
<header class="hero"><div class="wrap grid">
<div>
<h1>ISRIP technical blueprint: build on official sources, keep the sales layer separate</h1>
<p class="lead">This is Stage 1 of the India Scientific Research Intelligence Platform for Biolinx Lab System Pvt. Ltd. The backend MVP is already built and tested. The 100 pilot institutions and 16 data sources below were each checked against an official source on 12 December 2026.</p>
<div class="figs">
<div class="fig"><b>100</b><span>pilot institutions verified, {states} states and UTs</span></div>
<div class="fig"><b>16</b><span>data sources with access and licence notes</span></div>
<div class="fig"><b>38</b><span>automated tests passing (backend)</span></div>
<div class="fig"><b>2</b><span>sources licensed non-commercial only</span></div>
</div>
<div class="ask"><h3>Decision needed from Biolinx</h3><p>The ORCID public API and Shodhganga (PhD theses) allow non-commercial use only. Right now they are excluded from the Biolinx commercial layer. Using them there would need ORCID membership or INFLIBNET permission. See risk R2.</p></div>
</div>
<div class="bars"><h3>Pilot institutions by parent body</h3>{bars}
<p class="note">Weighted to life sciences, vaccines and bioprocess, with a deliberate mix of website platforms to test the crawler.</p></div>
</div></header>
<nav class="toc" aria-label="Sections"><div class="wrap scroll">{''.join(f'<a href="#{i}">{html.escape(t.split(".")[0])}. {html.escape(t.split(".",1)[1].strip()[:28])}</a>' for i,t in nav)}<a href="#pilot">Pilot list</a></div></nav>
<main class="wrap">
{body}
<h2 id="pilot">Full list: 100 pilot institutions</h2>
<p class="note">Each row shows the official website and the page where it was confirmed, checked on 2026-12-12. Access notes record what the crawler must respect.</p>
<div class="pilot"><div class="ctl"><input id="f" type="search" placeholder="Filter by name, city, state or focus" aria-label="Filter institutions"><select id="g" aria-label="Parent body"><option value="">All parent bodies</option></select></div>
<p class="note" id="cnt"></p>
<div class="scroll"><table class="stack" id="t"><thead><tr><th>#</th><th>Institution</th><th>Parent</th><th>City, state</th><th>Focus</th><th>Website</th><th>Verified from</th><th>Access note</th></tr></thead><tbody></tbody></table></div></div>
<footer>Source files: docs/BLUEPRINT.md, data/seed/pilot_institutions.csv and data/seed/data_sources.json in the repository mittal-Biolinx/isrpi. Prices were checked on 2026-12-12 and should be rechecked before purchase.</footer>
</main>
<script type="application/json" id="data">{data_json}</script>
<script>{{
const rows=JSON.parse(document.getElementById('data').textContent);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}})[c]);
const link=u=>u&&u.startsWith('http')?`<a href="${{esc(u)}}">${{esc(u.replace(/^https?:\\/\\//,'').slice(0,40))}}</a>`:esc(u);
const g=document.getElementById('g'),f=document.getElementById('f'),tb=document.querySelector('#t tbody'),cnt=document.getElementById('cnt');
[...new Set(rows.map(r=>r.parent))].forEach(p=>{{const o=document.createElement('option');o.value=p;o.textContent=p;g.appendChild(o)}});
function draw(){{const q=f.value.toLowerCase(),pg=g.value;const vis=rows.filter(r=>(!pg||r.parent===pg)&&(!q||[r.name,r.short,r.city,r.state,r.focus].join(' ').toLowerCase().includes(q)));
tb.innerHTML=vis.map(r=>`<tr><td>${{r.rank}}</td><td><b>${{esc(r.short)}}</b><br>${{esc(r.name)}}</td><td>${{esc(r.parent)}}</td><td>${{esc(r.city)}}, ${{esc(r.state)}}</td><td>${{esc(r.focus)}}</td><td>${{link(r.website)}}</td><td>${{link(r.evidence)}}</td><td>${{esc(r.access_note)}}</td></tr>`).join('');
cnt.textContent=`Showing ${{vis.length}} of ${{rows.length}}`;}}
f.addEventListener('input',draw);g.addEventListener('change',draw);draw();
}}</script>
</body></html>"""
(ROOT / "docs" / "blueprint.html").write_text(page)
print("ok", len(page))
