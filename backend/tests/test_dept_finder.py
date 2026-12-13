"""Department finder: reads menus and links only, follows robots.txt, never guesses addresses."""
import io

from openpyxl import Workbook, load_workbook

from app.services.dept_finder import fill_workbook, find_departments
from app.services.institution_import import _urls

NAV = '<nav><a href="/">Home</a><a href="/about">About</a><a href="/tenders">Tenders</a><a href="/people/all">Faculty</a></nav>'
UNI = {
    "/": f'<html><body>{NAV}<a href="/academics/departments">Departments</a><a href="/school-of-life-sciences">School of Life Sciences</a></body></html>',
    "/academics/departments": f'<html><body>{NAV}<ul><li><a href="/chem">Department of Chemistry</a></li>'
                              '<li><a href="/phys">Department of Physics</a></li><li><a href="/accounts">Accounts Section</a></li>'
                              '<li><a href="/bio">Biotechnology Department</a></li></ul></body></html>',
    "/chem": f'<html><body>{NAV}<a href="/chem/faculty">Faculty Members</a><a href="/chem/labs">Labs</a></body></html>',
    "/phys": f'<html><body>{NAV}<p>Physics department. No people link.</p></body></html>',
    "/bio": f'<html><body>{NAV}<a href="/bio/people">People</a></body></html>',
    "/school-of-life-sciences": f'<html><body>{NAV}<a href="/sls/scientists">Scientists</a></body></html>',
}


def _serve(site, pages):
    site.overrides.update(pages)


def test_finds_departments_and_their_people_pages(site, fetcher):
    _serve(site, UNI)
    r = find_departments(site.base + "/", fetcher)
    got = {f.department: (f.url.replace(site.base, ""), f.how) for f in r.found}
    assert got["Department of Chemistry"] == ("/chem/faculty", "people page")
    assert got["Biotechnology Department"] == ("/bio/people", "people page")
    assert got["School of Life Sciences"] == ("/sls/scientists", "people page")
    assert got["Department of Physics"] == ("/phys", "department page")  # no own people page: crawler starts here
    assert "Accounts Section" not in got  # administration is not a research department
    assert got[""] == ("/people/all", "institute people page")
    assert all(f.url.startswith(site.base) for f in r.found)  # only links that exist on the site


def test_unreadable_site_is_marked_not_guessed(fetcher):
    r = find_departments("http://127.0.0.1:9/", fetcher)
    assert r.found == [] and "could not be read" in r.note


def test_robots_txt_is_respected(site, fetcher):
    # fixture robots.txt disallows /private/
    _serve(site, {"/": '<html><body><a href="/private/depts">Departments</a><a href="/private/x">Department of Secrets</a></body></html>'})
    r = find_departments(site.base + "/", fetcher)
    assert r.found == [] and "No department" in r.note


def test_fill_workbook_adds_department_rows_and_import_reads_them(site, fetcher):
    _serve(site, UNI)
    wb = Workbook()
    ws = wb.active
    ws.title = "Institutions"
    ws.append(["Row ID", "Institution", "Official website (from ROR/OpenAlex)", "Researcher page URL(s) - FILL IN",
               "Department (optional)", "Your notes"])
    ws.append(["IN-0001", "Test University", site.base + "/", None, None, None])
    ws.append(["IN-0002", "Kept As Typed", site.base + "/", site.base + "/people/all", None, "mine"])
    buf = io.BytesIO()
    wb.save(buf)
    out = load_workbook(io.BytesIO(fill_workbook(buf.getvalue(), fetcher))).active
    rows = list(out.iter_rows(min_row=2, values_only=True))
    first = rows.index(next(r for r in rows if r[1] == "Test University"))
    block = [rows[first]] + [r for r in rows[first + 1:first + 6] if not r[1]]
    assert len(block) == 5 and all(r[3].startswith(site.base) for r in block)
    kept = next(r for r in rows if r[1] == "Kept As Typed")
    assert kept[3] == site.base + "/people/all" and kept[5].startswith("mine")  # a person's entries are kept


def test_cell_with_department_labels():
    got, bad = _urls("Chemistry: https://x.ac.in/chem/faculty\nhttps://x.ac.in/phys\nPhysics - https://x.ac.in/p2", "")
    assert got == {"https://x.ac.in/chem/faculty": "Chemistry", "https://x.ac.in/phys": "", "https://x.ac.in/p2": "Physics"}
    assert bad == []


# ---- real structures (link names and addresses as published on 13 Dec 2026; pages reduced to their links)
import httpx

from app.services.crawler.fetcher import Fetcher


def _mock_fetcher(pages: dict[str, str]) -> Fetcher:
    def handler(req: httpx.Request):
        u = str(req.url)
        if u.endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if u in pages:
            return httpx.Response(200, text=pages[u], headers={"content-type": "text/html"})
        return httpx.Response(404, text="not found")
    return Fetcher(min_delay=0, sleeper=lambda s: None, transport=httpx.MockTransport(handler))


def _page(links):
    return "<html><body>" + "".join(f'<a href="{u}">{a}</a>' for u, a in links) + "</body></html>"


IITD_MENU = [("https://home.iitd.ac.in/departments.php", "Departments"), ("https://home.iitd.ac.in/schools.php", "Schools"),
             ("https://home.iitd.ac.in/centres.php", "Centres"), ("https://civil.iitd.ac.in/", "Department of Civil & Environmental Engineering"),
             ("https://home.iitd.ac.in/for-faculty.php", "For Faculty and Staff"), ("https://webmail.iitd.ac.in/roundcube/", "IITD Email"),
             ("https://ocs.iitd.ac.in/ocs/", "Recruiters/Careers")]
IITD = {
    "https://home.iitd.ac.in/": _page(IITD_MENU),
    "https://home.iitd.ac.in/departments.php": _page(IITD_MENU + [
        ("https://beb.iitd.ac.in/", "Biochemical Engineering and Biotechnology"), ("https://chemistry.iitd.ac.in/", "Chemistry"),
        ("https://civil.iitd.ac.in/", "Department of Civil & Environmental Engineering"), ("https://physics.iitd.ac.in/", "Physics")]),
    "https://home.iitd.ac.in/schools.php": _page(IITD_MENU + [("https://bioschool.iitd.ac.in/", "Biological Sciences")]),
    "https://home.iitd.ac.in/centres.php": _page(IITD_MENU + [("https://csc.iitd.ac.in/", "Computer Services Centre"),
                                                              ("https://cas.iitd.ac.in/", "Atmospheric Sciences")]),
    "https://chemistry.iitd.ac.in/": _page([("https://chemistry.iitd.ac.in/faculty", "People"), ("https://chemistry.iitd.ac.in/staff", "Staff"),
                                           ("https://chemistry.iitd.ac.in/retfac", "Retired Faculty"),
                                           ("https://chemistry.iitd.ac.in/faculty", "Faculty")]),
}


def test_real_iit_delhi_layout():
    r = find_departments("https://home.iitd.ac.in/", _mock_fetcher(IITD))
    got = {f.department: f.url for f in r.found}
    assert got["Chemistry"] == "https://chemistry.iitd.ac.in/faculty"  # its own people page, not "Retired Faculty"
    assert got["Physics"] == "https://physics.iitd.ac.in/"  # page not readable here: listed as department page
    for d in ("Biochemical Engineering and Biotechnology", "Biological Sciences", "Atmospheric Sciences",
              "Department of Civil & Environmental Engineering"):
        assert d in got
    assert not {"IITD Email", "Recruiters/Careers", "Computer Services Centre", "For Faculty and Staff"} & set(got)


IARI_MENU = [("https://www.iari.res.in/sci_db/search.php", "Faculty & Staff"), ("https://www.iari.res.in/en/our-departments.php", "Divisions"),
             ("https://www.iari.res.in/en/schools-of-Basic-Sciences.php", "Basic Sciences"),
             ("https://www.iari.res.in/files/tenders/ULTRAFILTRATION_UNIT_10122026.pdf", "Tender notice for purchase of Ultrafiltration Unit")]
IARI = {
    "https://www.iari.res.in/": _page(IARI_MENU),
    "https://www.iari.res.in/en/our-departments.php": _page(IARI_MENU + [
        ("https://www.iari.res.in/en/our-departments.php?type=KVK", "KVKs"),
        ("https://www.iari.res.in/en/our-departments.php?type=Regional%20Station", "Regional Stations"),
        ("https://www.iari.res.in/en/introduction.php?div_id=9", "Biochemistry"),
        ("https://www.iari.res.in/en/introduction.php?div_id=9", ""),
        ("https://www.iari.res.in/en/introduction.php?div_id=14", "Entomology"),
        ("https://www.iari.res.in/en/introduction.php?div_id=36", "Seed Science and Technology (SST)")]),
    "https://www.iari.res.in/en/introduction.php?div_id=9": _page(IARI_MENU + [
        ("https://www.iari.res.in/en/introduction.php?div_id=9", "Introduction"), ("https://www.iari.res.in/en/labs.php?div_id=9", "Labs"),
        ("https://www.iari.res.in/sci_db/search.php?dv=K0FVb01WbU01cFZxQ0lLZGVwWUxlZz09", "Team"),
        ("https://www.iari.res.in/en/divisionalPublications.php?div_id=9", "Publications")]),
}


def test_real_iari_layout():
    r = find_departments("https://www.iari.res.in/", _mock_fetcher(IARI))
    got = {f.department: f.url for f in r.found}
    assert got["Biochemistry"] == "https://www.iari.res.in/sci_db/search.php?dv=K0FVb01WbU01cFZxQ0lLZGVwWUxlZz09"
    assert "Entomology" in got and "Seed Science and Technology (SST)" in got
    assert not {"KVKs", "Regional Stations", "Labs", "Publications"} & set(got)
    assert not any("tender" in u.lower() for u in got.values())
    assert got[""] == "https://www.iari.res.in/sci_db/search.php"  # institute-wide "Faculty & Staff" list


def test_find_departments_job_upload_run_download(db, site, fetcher, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.config import settings
    from app.db import get_db
    from app.main import app
    from app.services.dept_finder import run_job
    from app.seed.loader import ensure_admin
    monkeypatch.setattr(settings, "snapshot_dir", str(tmp_path))
    ensure_admin(db)
    db.commit()

    def _db():
        yield db
    app.dependency_overrides[get_db] = _db
    try:
        with TestClient(app) as c:
            tok = c.post("/api/auth/login", data={"username": "admin@isrip.local", "password": "change-me-now"}).json()["access_token"]
            h = {"Authorization": f"Bearer {tok}"}
            wb = Workbook()
            ws = wb.active
            ws.title = "Institutions"
            ws.append(["Row ID", "Institution", "Official website (from ROR/OpenAlex)", "Researcher page URL(s) - FILL IN"])
            ws.append(["IN-0001", "IIT Delhi", "https://home.iitd.ac.in/", None])
            buf = io.BytesIO()
            wb.save(buf)
            assert c.post("/api/department-finder", files={"file": ("x.xlsx", b"nope")}, headers=h).status_code == 422
            j = c.post("/api/department-finder", files={"file": ("ISRIP_batch_001.xlsx", buf.getvalue())}, headers=h).json()
            assert c.get(f"/api/department-finder/{j['id']}/download", headers=h).status_code == 404  # not ready
            run_job(db, j["id"], fetcher=_mock_fetcher(IITD))
            st = c.get("/api/department-finder", headers=h).json()[0]
            assert st["ready"] and st["done"] == 1 and st["total"] == 1
            r = c.get(f"/api/department-finder/{j['id']}/download", headers=h)
            assert r.status_code == 200 and "ISRIP_batch_001_with_departments.xlsx" in r.headers["content-disposition"]
            out = load_workbook(io.BytesIO(r.content)).active
            head = [x.value for x in out[1]]
            assert "Department (optional)" in head  # added to older files
            links = [row[3] for row in out.iter_rows(min_row=2, values_only=True) if row[3]]
            assert "https://chemistry.iitd.ac.in/faculty" in links and len(links) >= 6
    finally:
        app.dependency_overrides.clear()
