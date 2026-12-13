"""Import of the filled-in institution list (Excel batches made by scripts/build_institution_master.py)."""
import io
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import select

from app.models import CrawlRun, CrawlTarget, Institution

from .test_api import admin, client, login  # noqa: F401  (fixture)

BATCH = Path(__file__).resolve().parents[2] / "data" / "institution_batches" / "ISRIP_batch_001.xlsx"


def _filled(fills: dict[str, str]) -> bytes:
    wb = load_workbook(BATCH)
    ws = wb["Institutions"]
    head = [c.value for c in ws[1]]
    name_col, page_col = head.index("Institution") + 1, head.index("Researcher page URL(s) - FILL IN") + 1
    for row in range(2, ws.max_row + 1):
        n = ws.cell(row, name_col).value
        if n in fills:
            ws.cell(row, page_col).value = fills[n]
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _row(name):
    ws = load_workbook(BATCH)["Institutions"]
    head = [c.value for c in ws[1]]
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r[head.index("Institution")] == name:
            return dict(zip(head, r))


def test_batch_file_layout():
    ws = load_workbook(BATCH)["Institutions"]
    assert ws.max_row == 101  # 100 institutions + header
    assert "How to fill" in load_workbook(BATCH).sheetnames


def test_import_adds_pages_without_starting_crawls(client, db):
    pilot = _row("Central Salt and Marine Chemicals Research Institute")  # pilot institute already in the app
    new = _row("Physical Research Laboratory")
    assert pilot and new and pilot["Already in app"]
    fills = {pilot["Institution"]: "https://www.csmcri.res.in/our-team\nnot-a-link",
             new["Institution"]: "https://www.prl.res.in/prl-eng/faculty, https://people.example.org/prl"}
    runs_before = db.query(CrawlRun).count()
    h = admin(client)
    assert client.post("/api/institutions/import", files={"file": ("b.xlsx", _filled(fills))},
                       headers=login(client, "viewer@x.in", "viewerpass1")).status_code == 403
    r = client.post("/api/institutions/import", files={"file": ("ISRIP_batch_001.xlsx", _filled(fills))}, headers=h)
    assert r.status_code == 200, r.text
    rep = r.json()
    ws = load_workbook(BATCH)["Institutions"]
    prefilled = sum(1 for r in ws.iter_rows(min_row=2, values_only=True) if r[12])  # checked pilot pages
    assert rep["rows_read"] == 100 and rep["rows_with_links"] == 2 + prefilled
    assert any("not-a-link" in p for p in rep["problems"]) and any("example.org" in p for p in rep["problems"])
    # pilot matched (not duplicated) and its page added to the existing site
    assert db.scalars(select(Institution).where(Institution.name.like("%Salt and Marine%"))).all().__len__() == 1
    csm = db.scalar(select(Institution).where(Institution.name.like("%Salt and Marine%")))
    t = db.scalar(select(CrawlTarget).where(CrawlTarget.institution_id == csm.id))
    assert "https://www.csmcri.res.in/our-team" in t.seed_urls
    # new institution created with ROR id; off-site link becomes its own site to crawl
    prl = db.scalar(select(Institution).where(Institution.name == "Physical Research Laboratory"))
    assert prl.ror_id == new["ROR ID"] and prl.domain == "prl.res.in"
    starts = sorted(t.start_url for t in db.scalars(select(CrawlTarget).where(CrawlTarget.institution_id == prl.id)))
    assert len(starts) == 2 and any("people.example.org" in s for s in starts)
    assert db.query(CrawlRun).count() == runs_before  # nothing queued
    # uploading the same file again changes nothing
    rep2 = client.post("/api/institutions/import", files={"file": ("x.xlsx", _filled(fills))}, headers=h).json()
    assert rep2["pages_added"] == 0 and rep2["pages_already_known"] >= 3 and rep2["institutions_created"] == 0


def test_import_rejects_other_files(client):
    r = client.post("/api/institutions/import", files={"file": ("x.xlsx", b"hello")}, headers=admin(client))
    assert r.status_code == 422 and "Excel" in r.json()["detail"]


def test_department_rows_under_an_institute(client, db, site, fetcher):
    from app.services.crawler.engine import run_crawl
    from app.models import Researcher
    h = admin(client)
    wb = load_workbook(BATCH)
    ws = wb["Institutions"]
    head = [c.value for c in ws[1]]
    name_c, page_c, dept_c = (head.index(x) + 1 for x in ("Institution", "Researcher page URL(s) - FILL IN",
                                                            "Department (optional)"))
    row = next(r for r in range(2, ws.max_row + 1) if ws.cell(r, name_c).value == "Physical Research Laboratory")
    ws.cell(row, page_c).value = site.base + "/people/faculty.html"
    ws.cell(row, dept_c).value = "Space and Atmospheric Sciences"
    ws.insert_rows(row + 1, 1)  # a department row: only link + department filled
    ws.cell(row + 1, page_c).value = site.base + "/people/scholars.html"
    ws.cell(row + 1, dept_c).value = "Astronomy"
    buf = io.BytesIO()
    wb.save(buf)
    rep = client.post("/api/institutions/import", files={"file": ("b.xlsx", buf.getvalue())}, headers=h).json()
    assert rep["department_rows"] == 1 and rep["rows_read"] == 100
    prl = db.scalar(select(Institution).where(Institution.name == "Physical Research Laboratory"))
    targets = db.scalars(select(CrawlTarget).where(CrawlTarget.institution_id == prl.id)).all()
    t = next(t for t in targets if site.base in t.start_url)
    assert t.seed_labels == {site.base + "/people/faculty.html": "Space and Atmospheric Sciences",
                             site.base + "/people/scholars.html": "Astronomy"}
    # people found on a labelled page get that department (unless the page itself names one)
    run_crawl(db, t.id, fetcher=fetcher)
    depts = {a.unit.name for r in db.scalars(select(Researcher)) for a in r.affiliations
             if a.institution_id == prl.id and a.unit}
    assert "Space and Atmospheric Sciences" in depts or "Astronomy" in depts
