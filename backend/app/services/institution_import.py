"""Import the institution list (Excel batches from scripts/build_institution_master.py) once a person has filled in
the page(s) where each institution lists its researchers. Each link becomes a starting page for that institution's
crawl. Nothing is crawled by the import itself: a person starts each crawl from the Crawler screen."""
from __future__ import annotations

import io
import re
from urllib.parse import urlsplit

from openpyxl import load_workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import CrawlTarget, Institution
from .crawler.discovery import registrable

COLS = {"rid": "row id", "name": "institution", "type": "type", "parent": "parent body", "city": "city",
        "state": "state", "website": "official website", "ror": "ror id", "oa": "openalex id",
        "pages": "researcher page url", "dept": "department"}


def _header_map(header: list) -> dict[str, int]:
    out = {}
    for i, h in enumerate(header):
        h = str(h or "").strip().lower()
        for key, start in COLS.items():
            if key not in out and h.startswith(start):
                out[key] = i
    return out


URL_RE = re.compile(r"https?://[^\s,;]+", re.I)


def _urls(cell, default_dept: str = "") -> tuple[dict[str, str], list[str]]:
    """Links in a cell, each with its department. A line may name the department before the link,
    e.g. "Chemistry: https://...". Returns ({url: department}, [things that are not links])."""
    good: dict[str, str] = {}
    bad = []
    for line in str(cell or "").splitlines():
        found = URL_RE.findall(line)
        rest = URL_RE.sub(" ", line)
        if not found:
            bad += [w for w in re.split(r"[\s,;]+", line.strip()) if w]
            continue
        label = re.sub(r"\s+", " ", rest).strip(" :-\u2013|,;") if len(found) == 1 else ""
        for u in found:
            u = u.rstrip(".)")
            if re.match(r"^https?://[^/\s]+\.[^/\s]+", u, re.I):
                good.setdefault(u, label[:200] or default_dept)
            else:
                bad.append(u)
    return good, bad


def _find_institution(db: Session, ror: str, name: str, website: str) -> Institution | None:
    if ror:
        inst = db.scalar(select(Institution).where(Institution.ror_id == ror))
        if inst:
            return inst
    inst = db.scalar(select(Institution).where(func.lower(Institution.name) == name.lower()))
    if inst:
        return inst
    if website:
        dom = registrable(urlsplit(website).netloc)
        same = db.scalars(select(Institution).where(Institution.domain == dom)).all()
        if len(same) == 1:  # a domain shared by several units is not proof of identity
            return same[0]
    return None


def import_workbook(db: Session, data: bytes, filename: str = "") -> dict:
    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:
        return {"ok": False, "error": "This file could not be opened as an Excel (.xlsx) file."}
    ws = wb["Institutions"] if "Institutions" in wb.sheetnames else wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    cols = _header_map(list(next(rows, []) or []))
    if "name" not in cols or "pages" not in cols:
        return {"ok": False, "error": "This doesn't look like an ISRIP institution list: the 'Institution' and "
                                      "'Researcher page URL(s)' columns were not found."}
    rep = {"ok": True, "file": filename, "rows_read": 0, "rows_with_links": 0, "institutions_created": 0,
           "institutions_matched": 0, "sites_added": 0, "pages_added": 0, "pages_already_known": 0, "problems": []}

    def get(r, k):
        i = cols.get(k)
        v = r[i] if i is not None and i < len(r) else None
        return str(v).strip() if v is not None else ""

    last = None  # (row values) of the last institution row: extra rows below it are its departments
    seen_inst: set[int] = set()
    for r in rows:
        if not r:
            continue
        if get(r, "name"):
            last = r
            rep["rows_read"] += 1
        elif last is None or not get(r, "pages"):
            continue  # an empty row
        else:
            rep["department_rows"] = rep.get("department_rows", 0) + 1
        base = r if get(r, "name") else last
        rid, name = get(base, "rid"), get(base, "name")
        urls, bad = _urls(get(r, "pages"), get(r, "dept"))
        for b in bad:
            rep["problems"].append(f"{rid or name}: '{b[:80]}' is not a full web link (must start with http:// or https://)")
        if not urls:
            continue
        rep["rows_with_links"] += 1
        website = get(base, "website")
        inst = _find_institution(db, get(base, "ror"), name, website)
        if inst:
            if inst.id not in seen_inst:
                rep["institutions_matched"] += 1
        else:
            r = base
            oa = get(r, "oa")
            inst = Institution(name=name[:300], category=get(r, "type")[:120], agency=get(r, "parent").split(";")[0][:120],
                               website=(website or next(iter(urls)))[:500], city=get(r, "city")[:120], state=get(r, "state")[:120],
                               ror_id=get(r, "ror")[:60],
                               source_url=(f"https://openalex.org/{oa}" if oa else "")[:500])
            inst.domain = registrable(urlsplit(inst.website).netloc)
            db.add(inst)
            db.flush()
            rep["institutions_created"] += 1
        seen_inst.add(inst.id)
        if not inst.directory_url:
            inst.directory_url = next(iter(urls))[:500]
        targets = db.scalars(select(CrawlTarget).where(CrawlTarget.institution_id == inst.id)).all()
        for u, dept in urls.items():
            dom = registrable(urlsplit(u).netloc)
            # the crawler follows links only within the start page's site, so each site needs its own target
            t = next((t for t in targets if registrable(urlsplit(t.start_url).netloc) == dom), None)
            if t is None:
                start = inst.website if registrable(urlsplit(inst.website).netloc) == dom else \
                    f"{urlsplit(u).scheme}://{urlsplit(u).netloc}/"
                t = CrawlTarget(institution_id=inst.id, start_url=start[:1000], seed_urls=[])
                db.add(t)
                db.flush()  # the next row of the same institute must find this site
                targets.append(t)
                rep["sites_added"] += 1
                if dom != inst.domain:
                    rep["problems"].append(f"{rid or name}: {u} is on a different website ({dom}) than the one listed "
                                           f"({inst.domain}); it was added as a separate site to crawl")
            if u in (t.seed_urls or []):
                rep["pages_already_known"] += 1
            else:
                t.seed_urls = list(t.seed_urls or []) + [u[:1000]]
                rep["pages_added"] += 1
            if dept and (t.seed_labels or {}).get(u) != dept:
                t.seed_labels = {**(t.seed_labels or {}), u: dept}
                rep["departments_named"] = rep.get("departments_named", 0) + 1
            db.flush()
    db.commit()
    return rep
