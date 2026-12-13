"""Find each institution's department / division pages and, where there is one, the page listing that department's
researchers. Used to pre-fill the institution Excel batches. Runs on the owner's computer through the normal Fetcher,
so robots.txt, the 5-second wait and every other crawl rule apply. It only reads menus and links: it never guesses
an address, and an institution where nothing is found is marked so a person can look by hand."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Callable
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from openpyxl import load_workbook
from openpyxl.styles import PatternFill

from .crawler.discovery import NEGATIVE_TERMS, _score_text, normalise_url, same_site
from .crawler.fetcher import Fetcher

UNIT_WORDS = r"(department|dept\.?|division|school|centre|center|laboratory|unit|faculty of)"
UNIT_RE = re.compile(rf"^{UNIT_WORDS}\s+(of|for|in)\s+\S|\S\s+{UNIT_WORDS}$|^{UNIT_WORDS}\s*[:\-–]\s*\S", re.I)
HUB_RE = re.compile(r"^(all\s+)?(academic\s+|research\s+|scientific\s+)?(departments?|divisions?|schools?|centres?|centers?|"
                    r"academic units|units|research areas|areas of research|research groups|r\s?&\s?d (areas|divisions))$", re.I)
HUB_PATH = re.compile(r"/(departments?|divisions?|schools|centres|centers|academic-units|research-divisions|rnd|r-and-d)/?$", re.I)
PEOPLE_WORDS = re.compile(r"\b(faculty|scientists?|researchers|people|team|members|directory|staff)\b", re.I)
NOT_PEOPLE = re.compile(r"retired|former|emeriti|emeritus|alumni|for faculty|recruit|join|position|vacanc|opening|"
                        r"non-teaching|administrative|technical staff|ministerial|welfare|club|quarters|"
                        r"login|portal|mail|corner|development programme|fdp|award", re.I)


def people_rank(anchor: str) -> int:
    """How likely a link text leads to a list of researchers (0 = not at all)."""
    a = anchor.strip()
    if not a or len(a) > 45 or not PEOPLE_WORDS.search(a) or NOT_PEOPLE.search(a):
        return 0
    if re.search(r"faculty|scientist|researcher", a, re.I):
        return 3
    if re.search(r"people|team|members|directory", a, re.I):
        return 2
    return 1  # "Staff": may be only administrative staff


GENERIC = re.compile(r"^(home|about( us)?|contact( us)?|overview|introduction|more|read more|view all|see all|click here|"
                     r"news|events?|gallery|login|sitemap|faq|help|vision|mission|history|services|labs?|"
                     r"publications|achievements|research programs?|hindi|english|हिन्दी|\W*)$", re.I)
PLURAL_HUB = re.compile(r"(centers|centres|stations|units|divisions|departments|directorates|kvks|schools|"
                        r"laboratories|labs|groups)$", re.I)
NOT_UNIT = re.compile(r"e-?mail|webmail|computer (services )?cent|it services|services cent|careers?|recruiters|"
                      r"endowment|donat|\bgive\b|intranet|erp\b|moodle|\blms\b|portal|administration|accounts|tender|purchase|store|estate|security|vigilance|hindi|rti|library|"
                      r"hostel|canteen|guest house|placement|alumni|admission|examination|sports|medical unit|"
                      r"dispensary|finance|recruitment|career|notice|news|event|gallery|press", re.I)

MAX_HUBS, MAX_UNITS_LISTED, MAX_UNITS_VISITED = 5, 60, 25


@dataclass
class Found:
    department: str
    url: str
    how: str  # "people page" | "department page" | "institute people page"


@dataclass
class Result:
    found: list[Found] = field(default_factory=list)
    note: str = ""
    pages_read: int = 0


def _anchor(a) -> str:
    return re.sub(r"\s+", " ", a.get_text(" ", strip=True)).strip(" »›>|-–:")[:150]


def _links(html: str, base: str, site: str) -> list[tuple[str, str]]:
    soup = BeautifulSoup(html, "lxml")
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        u = normalise_url(a["href"], base)
        if not u or u in seen or not same_site(u, site):
            continue
        seen.add(u)
        out.append((u, _anchor(a)))
    return out


def _plausible(anchor: str) -> bool:
    return 3 <= len(anchor) <= 120 and not NOT_UNIT.search(anchor) and not GENERIC.search(anchor) \
        and _score_text(anchor, NEGATIVE_TERMS) >= 0 and not HUB_RE.search(anchor) \
        and not PLURAL_HUB.search(anchor) and not people_rank(anchor) and not re.search(r"\d{4}|\.pdf", anchor, re.I)


def _is_unit(anchor: str) -> bool:
    """On any page: the link text itself says it is a department, division, school, centre..."""
    return _plausible(anchor) and bool(UNIT_RE.search(anchor))


def _is_unit_on_hub(url: str, anchor: str, home_links: set[str], home_host: str) -> bool:
    """On a 'Departments' / 'Divisions' page the list often gives just the subject ("Chemistry", "Entomology").
    Accept such a link when it is part of that page's own content (not the site-wide menu), or points to a
    department's own sub-site (chemistry.iitd.ac.in), or says it is a unit."""
    if not _plausible(anchor) or url.endswith("#") or "#" in url:
        return False
    if _is_unit(anchor):
        return True
    host = urlsplit(url).netloc.lower().removeprefix("www.")
    if re.match(r"(web)?mail|erp|ocs|intranet|moodle|lms|portal|library|lib|alumni|endowment|placement|tp\.", host):
        return False
    return url not in home_links or (host != home_host and host.count(".") >= 2)


def find_departments(website: str, fetcher: Fetcher) -> Result:
    res = Result()

    def get(url):
        r = fetcher.fetch(url)
        res.pages_read += 1
        if r.blocked_reason:
            return None, f"blocked: {r.blocked_reason}"
        if r.error or not r.status or r.status >= 400 or not (r.text or r.body):
            return None, r.error or f"HTTP {r.status}"
        if "html" not in (r.content_type or "html"):
            return None, "not a web page"
        return (r.text or r.body.decode("utf-8", "replace")), ""

    home, err = get(website)
    if home is None:
        res.note = f"Website could not be read ({err}). Please check the address."
        return res
    site = website
    links = _links(home, website, site)
    home_links = {u for u, _ in links}
    home_host = urlsplit(website).netloc.lower().removeprefix("www.")
    people_inst = sorted([(u, a) for u, a in links if people_rank(a)], key=lambda x: -people_rank(x[1]))
    hubs = [(u, a) for u, a in links if HUB_RE.search(a) or HUB_PATH.search(urlsplit(u).path)]
    hubs = list(dict(hubs).items())[:MAX_HUBS]
    hub_urls = {u for u, _ in hubs}
    units: dict[str, str] = {}
    for u, a in links:
        if _is_unit(a):
            units.setdefault(u, a)
    for u, _ in hubs:
        html, _e = get(u)
        if html:
            for v, a in _links(html, u, site):
                if v not in hub_urls and _is_unit_on_hub(v, a, home_links, home_host):
                    units.setdefault(v, a)
    # the same department linked under two addresses: keep the first
    by_name: dict[str, str] = {}
    for u, a in list(units.items()):
        k = a.lower()
        if k in by_name:
            units.pop(u)
        else:
            by_name[k] = u
    blocked = [u for u in units if not fetcher.allowed(u)]
    for u in blocked:  # robots.txt forbids it: the crawler could not read it either
        units.pop(u)
    people_inst = [(u, a) for u, a in people_inst if fetcher.allowed(u)]
    unit_list = list(units.items())[:MAX_UNITS_LISTED]
    for i, (u, name) in enumerate(unit_list):
        if i < MAX_UNITS_VISITED:
            html, _e = get(u)
            cands = [(v, a) for v, a in _links(html, u, site) if people_rank(a)] if html else []
            # a people link shared by every department (site-wide menu) is not this department's own page
            cands = [(v, a) for v, a in cands if v not in home_links]
            ppl = [v for v, a in sorted(cands, key=lambda x: -people_rank(x[1]))]
            if ppl:
                res.found.append(Found(name, ppl[0], "people page"))
                continue
        res.found.append(Found(name, u, "department page"))
    for u, a in people_inst[:3]:
        if all(f.url != u for f in res.found):
            res.found.append(Found("", u, "institute people page"))
    if not res.found:
        res.note = "No department or people page found automatically. Please look on the website by hand."
    elif len(units) > MAX_UNITS_LISTED:
        res.note = f"{len(units)} units found; only the first {MAX_UNITS_LISTED} are listed."
    return res


# ---------------------------------------------------------------- Excel in, Excel out
def fill_workbook(data: bytes, fetcher: Fetcher, progress: Callable[[int, int, str], bool] | None = None) -> bytes:
    """Return the batch with department rows added under each institution. Links a person already typed are kept.
    progress(done, total, name) is called after each institution; returning False stops early."""
    wb = load_workbook(io.BytesIO(data))
    ws = wb["Institutions"] if "Institutions" in wb.sheetnames else wb.worksheets[0]
    head = [str(c.value or "").strip().lower() for c in ws[1]]

    def col(start):
        return next((i + 1 for i, h in enumerate(head) if h.startswith(start)), None)

    c_name, c_web, c_link = col("institution"), col("official website"), col("researcher page url")
    c_dept, c_note = col("department"), col("your notes")
    if not (c_name and c_web and c_link):
        raise ValueError("This doesn't look like an ISRIP institution list.")
    if not c_dept:  # older batch files: add the column
        c_dept = ws.max_column + 1
        ws.cell(1, c_dept).value = "Department (optional)"
    if not c_note:
        c_note = ws.max_column + 1
        ws.cell(1, c_note).value = "Your notes"
    auto = PatternFill("solid", fgColor="E2EFDA")
    rows = [r for r in range(2, ws.max_row + 1) if ws.cell(r, c_name).value]
    today = date.today().isoformat()
    # work from the bottom up so inserted rows don't shift the rows still to do
    done = 0
    results = {}
    for r in rows:
        name = str(ws.cell(r, c_name).value)
        web = str(ws.cell(r, c_web).value or "").strip()
        if web.startswith("http"):
            results[r] = find_departments(web, fetcher)
        else:
            results[r] = Result(note="No website listed.")
        done += 1
        if progress and progress(done, len(rows), name) is False:
            break
    for r in sorted(results, reverse=True):
        res = results[r]
        existing = str(ws.cell(r, c_link).value or "").strip()
        known = set(re.findall(r"https?://\S+", existing))
        new = [f for f in res.found if f.url not in known]
        note = res.note or f"{len(res.found)} page(s) found automatically on {today}; please check."
        old_note = str(ws.cell(r, c_note).value or "").strip()
        ws.cell(r, c_note).value = (old_note + "\n" if old_note else "") + note
        if not new:
            continue
        first = 0
        if not existing:
            ws.cell(r, c_link).value = new[0].url
            ws.cell(r, c_dept).value = new[0].department or None
            ws.cell(r, c_link).fill = ws.cell(r, c_dept).fill = auto
            first = 1
        extra = new[first:]
        if extra:
            ws.insert_rows(r + 1, len(extra))
            for k, f in enumerate(extra):
                ws.cell(r + 1 + k, c_link).value = f.url
                ws.cell(r + 1 + k, c_dept).value = f.department or None
                ws.cell(r + 1 + k, c_note).value = f"found automatically ({f.how})"
                for c in (c_link, c_dept):
                    ws.cell(r + 1 + k, c).fill = auto
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


# ---------------------------------------------------------------- background job
def job_dir(job_id: int):
    from pathlib import Path

    from ..config import settings
    d = Path(settings.snapshot_dir) / "_department_finder" / str(job_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def run_job(db, job_id: int, fetcher: Fetcher | None = None):
    from ..models import Job
    job = db.get(Job, job_id)
    d = job_dir(job_id)
    data = (d / "input.xlsx").read_bytes()
    own = fetcher is None
    fetcher = fetcher or Fetcher()

    def progress(done, total, name):
        db.refresh(job)
        stop = bool(job.payload.get("stop"))
        job.payload = {**job.payload, "done": done, "total": total, "current": name}
        db.commit()
        return not stop

    try:
        out = fill_workbook(data, fetcher, progress)
    finally:
        if own:
            fetcher.close()
    (d / "output.xlsx").write_bytes(out)
    db.refresh(job)
    job.payload = {**job.payload, "ready": True, "stopped": bool(job.payload.get("stop"))}
    db.commit()
