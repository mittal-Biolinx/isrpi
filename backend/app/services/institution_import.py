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
        "pages": "researcher page url"}


def _header_map(header: list) -> dict[str, int]:
    out = {}
    for i, h in enumerate(header):
        h = str(h or "").strip().lower()
        for key, start in COLS.items():
            if key not in out and h.startswith(start):
                out[key] = i
    return out


def _urls(cell) -> tuple[list[str], list[str]]:
    good, bad = [], []
    for part in re.split(r"[\s,;]+", str(cell or "").strip()):
        if not part:
            continue
        if re.match(r"^https?://[^/\s]+\.[^/\s]+", part, re.I):
            good.append(part.rstrip(".)"))
        else:
            bad.append(part)
    return list(dict.fromkeys(good)), bad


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

    for r in rows:
        if not r or not get(r, "name"):
            continue
        rep["rows_read"] += 1
        rid, name = get(r, "rid"), get(r, "name")
        urls, bad = _urls(r[cols["pages"]] if cols["pages"] < len(r) else "")
        for b in bad:
            rep["problems"].append(f"{rid or name}: '{b[:80]}' is not a full web link (must start with http:// or https://)")
        if not urls:
            continue
        rep["rows_with_links"] += 1
        website = get(r, "website")
        inst = _find_institution(db, get(r, "ror"), name, website)
        if inst:
            rep["institutions_matched"] += 1
        else:
            oa = get(r, "oa")
            inst = Institution(name=name[:300], category=get(r, "type")[:120], agency=get(r, "parent").split(";")[0][:120],
                               website=(website or urls[0])[:500], city=get(r, "city")[:120], state=get(r, "state")[:120],
                               ror_id=get(r, "ror")[:60],
                               source_url=(f"https://openalex.org/{oa}" if oa else "")[:500])
            inst.domain = registrable(urlsplit(inst.website).netloc)
            db.add(inst)
            db.flush()
            rep["institutions_created"] += 1
        if not inst.directory_url:
            inst.directory_url = urls[0][:500]
        targets = db.scalars(select(CrawlTarget).where(CrawlTarget.institution_id == inst.id)).all()
        for u in urls:
            dom = registrable(urlsplit(u).netloc)
            # the crawler follows links only within the start page's site, so each site needs its own target
            t = next((t for t in targets if registrable(urlsplit(t.start_url).netloc) == dom), None)
            if t is None:
                start = inst.website if registrable(urlsplit(inst.website).netloc) == dom else \
                    f"{urlsplit(u).scheme}://{urlsplit(u).netloc}/"
                t = CrawlTarget(institution_id=inst.id, start_url=start[:1000], seed_urls=[])
                db.add(t)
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
    db.commit()
    return rep
