import io

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import func, select

from app.db import get_db
from app.main import app
from app.models import Researcher, User
from app.security import hash_password
from app.services.crawler.engine import run_crawl

from .conftest import make_inst


@pytest.fixture()
def client(db, site, fetcher):
    from app.seed.loader import ensure_admin, load_institutions
    load_institutions(db)
    ensure_admin(db)
    db.add(User(email="viewer@x.in", role="viewer", password_hash=hash_password("viewerpass1")))
    db.add(User(email="sales@x.in", role="sales", password_hash=hash_password("salespass12")))
    db.commit()
    inst, target = make_inst(db, site.base)
    run_crawl(db, target.id, fetcher=fetcher)

    def _db():
        yield db
    app.dependency_overrides[get_db] = _db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login(c, email, pw):
    r = c.post("/api/auth/login", data={"username": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def admin(c):
    return login(c, "admin@isrip.local", "change-me-now")


def test_auth_required_and_bad_password(client):
    assert client.get("/api/dashboard").status_code == 401
    assert client.post("/api/auth/login", data={"username": "admin@isrip.local", "password": "nope"}).status_code == 401


def test_rbac(client):
    v = login(client, "viewer@x.in", "viewerpass1")
    assert client.get("/api/researchers", headers=v).status_code == 200
    assert client.post("/api/export/xlsx", json={"q": ""}, headers=v).status_code == 403
    assert client.get("/api/commercial/leads", headers=v).status_code == 403
    assert client.post("/api/crawl/targets/1/run", headers=v).status_code == 403
    s = login(client, "sales@x.in", "salespass12")
    assert client.get("/api/commercial/leads", headers=s).status_code == 200
    assert client.get("/api/audit", headers=s).status_code == 403


def test_dashboard_matches_database(client, db):
    h = admin(client)
    d = client.get("/api/dashboard", headers=h).json()
    assert d["researchers_total"] == db.scalar(select(func.count()).select_from(Researcher).where(Researcher.merged_into_id.is_(None)))
    assert d["institutions"] == 101  # 100 pilot + 1 fictional test institute
    assert d["phd_scholars"] == 3 and d["researchers_C"] == 1
    assert d["crawler_success_rate"] is not None and 0 < d["crawler_success_rate"] <= 1
    assert any(x["state"] == "Maharashtra" for x in d["by_state"])


@pytest.mark.parametrize("q,expect_in,expect_out", [
    ("Show all scientists in India working on monoclonal antibodies", {"Anita Rao"}, {"Vikram Sethi"}),
    ("Find PhD scholars working on mammalian cell culture in Maharashtra", {"Priya Nair"}, {"Anita Rao"}),
    ("List CSIR scientists working on protein purification", {"Anita Rao"}, {"Priya Nair"}),
    ("Find researchers involved in vaccine development", {"Meera K. Iyer"}, {"Anita Rao"}),
    ("Find principal investigators working on sterility testing", {"Vikram Sethi"}, {"Anita Rao"}),
    ("Who works on bioreactors?", {"Rahul Deshpande", "Anita Rao"}, {"Meera K. Iyer"}),
    ("researchers working on chromatography", {"Sana Qureshi", "Anita Rao"}, set()),
    ("Find PhD scholars working on cell culture in Gujarat", set(), {"Priya Nair"}),
])
def test_natural_language_search(client, q, expect_in, expect_out):
    h = admin(client)
    r = client.post("/api/search", json={"q": q}, headers=h).json()
    names = {x["full_name"] for x in r["items"]}
    assert expect_in <= names, (q, names, r["interpretation"])
    assert not (expect_out & names), (q, names)


def test_lab_search_and_historical_excluded(client):
    h = admin(client)
    r = client.post("/api/search", json={"q": "Show all laboratories conducting chromatography research"}, headers=h).json()
    assert r["entity"] == "laboratories" and r["total"] >= 1
    r = client.post("/api/search", json={"q": "enzyme technology"}, headers=h).json()
    assert "Gopal Krishnan" not in {x["full_name"] for x in r["items"]}
    r = client.post("/api/search", json={"q": "enzyme technology", "include_historical": True}, headers=h).json()
    assert "Gopal Krishnan" in {x["full_name"] for x in r["items"]}


def test_excel_export_with_attribution_and_audit(client):
    h = admin(client)
    r = client.post("/api/export/xlsx", json={"q": "microbiology"}, headers=h)
    assert r.status_code == 200
    wb = load_workbook(io.BytesIO(r.content))
    ws = wb.active
    header = [c.value for c in ws[1]]
    assert "Source URL" in header and "Verification" in header
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    assert rows and all(row[header.index("Source URL")] for row in rows)
    assert "About this export" in wb.sheetnames
    logs = client.get("/api/exports", headers=h).json()
    assert logs[0]["rows"] == len(rows)
    csv = client.post("/api/export/csv", json={"q": ""}, headers=h)
    assert csv.status_code == 200 and b"Source URL" in csv.content


def test_researcher_profile_has_sources(client, db):
    h = admin(client)
    rid = db.scalar(select(Researcher.id).where(Researcher.full_name == "Anita Rao"))
    p = client.get(f"/api/researchers/{rid}", headers=h).json()
    assert p["orcid"] == "0000-0002-1825-0097"
    assert all(a["evidence"]["url"] for a in p["affiliations"])
    assert p["supervises"] and p["supervises"][0]["scholar"] == "Priya Nair"
    assert any(s["reasoning"] for s in p["specialisation_detail"])


def test_review_and_duplicate_workflow(client):
    h = admin(client)
    q = client.get("/api/review", headers=h).json()
    assert "total" in q
    # correction request is public and lands in the review queue
    r = client.post("/api/public/corrections", json={"researcher_id": 1, "kind": "removal", "requester_name": "Test User",
                                                     "requester_email": "t@example.org", "message": "Please remove my record"})
    assert r.status_code == 200
    cid = r.json()["id"]
    assert client.post(f"/api/corrections/{cid}", json={"status": "resolved", "resolution": "removed"}, headers=h).status_code == 200
    assert client.get("/api/researchers/1", headers=h).status_code == 404  # suppressed


def test_commercial_layer_separate_and_evidence_based(client):
    s = login(client, "sales@x.in", "salespass12")
    res = client.post("/api/commercial/leads/rebuild", headers=s).json()
    assert res["created"] > 0
    leads = client.get("/api/commercial/leads", headers=s).json()
    by = {l["researcher"]: l for l in leads["items"]}
    assert "Chromatography products" in by["Anita Rao"]["categories"]
    assert "Biological indicators" in by["Vikram Sethi"]["categories"]
    assert all(x.get("evidence_url") for l in leads["items"] for x in l["relevance"])
    lid = by["Anita Rao"]["id"]
    assert client.patch(f"/api/commercial/leads/{lid}", json={"crm_status": "qualified"}, headers=s).json()["crm_status"] == "qualified"
    x = client.post("/api/commercial/leads/export", json={}, headers=s)
    assert x.status_code == 200
    inst = client.get("/api/commercial/leads?level=institution", headers=s).json()
    assert inst["total"] >= 1


def test_institution_registry_and_crawl_registration(client):
    h = admin(client)
    r = client.get("/api/institutions?agency=CSIR&pilot=true", headers=h).json()
    assert r["total"] == 19
    new = client.post("/api/institutions", json={"name": "New Fictional Lab", "website": "https://newlab.example.res.in/",
                                                 "state": "Kerala", "category": "State R&D"}, headers=h).json()
    det = client.get(f"/api/institutions/{new['id']}", headers=h).json()
    assert det["crawl_targets"][0]["start_url"] == "https://newlab.example.res.in/"
    q = client.post(f"/api/crawl/targets/{det['crawl_targets'][0]['id']}/run", headers=h).json()
    assert q["status"] == "queued"
    assert len(client.get("/api/sources", headers=h).json()) >= 15


def test_run_queued_once_and_cancel(client):
    h = admin(client)
    tid = client.get("/api/crawl/targets", headers=h).json()[0]["id"]
    r1 = client.post(f"/api/crawl/targets/{tid}/run", headers=h).json()
    r2 = client.post(f"/api/crawl/targets/{tid}/run", headers=h).json()
    assert r2["run_id"] == r1["run_id"] and r2.get("already")
    assert client.post(f"/api/crawl/runs/{r1['run_id']}/cancel", headers=h).json()["status"] == "cancelled"
    r3 = client.post(f"/api/crawl/targets/{tid}/run", headers=h).json()
    assert r3["run_id"] != r1["run_id"] and not r3.get("already")


def test_worker_skips_cancelled_run(db):
    from app.models import CrawlRun, CrawlTarget, Institution, Job
    from app.worker import run_one
    inst = Institution(name="Cancel Test Institute", short_name="CTI", category="Other")
    db.add(inst)
    db.flush()
    t = CrawlTarget(institution_id=inst.id, start_url="https://example.invalid/")
    db.add(t)
    db.flush()
    run = CrawlRun(target_id=t.id, status="cancelled")
    db.add(run)
    db.flush()
    job = Job(kind="crawl", payload={"target_id": t.id, "run_id": run.id})
    db.add(job)
    db.commit()
    assert run_one(db) is True
    assert db.get(Job, job.id).status == "cancelled" and db.get(CrawlRun, run.id).status == "cancelled"
