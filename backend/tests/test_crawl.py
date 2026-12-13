from sqlalchemy import func, select

from app.models import (Affiliation, CrawlPage, DuplicateCandidate, Evidence, PhdRecord, Researcher,
                        ResearcherSpecialisation, ReviewItem, TaxonomyNode)
from app.services.crawler.engine import run_crawl
from app.services.extraction.heuristic import PersonCandidate
from app.services.identity import ingest_candidate, merge_researchers

from .conftest import SITE, make_inst


def _by_name(db):
    return {r.full_name: r for r in db.scalars(select(Researcher))}


def test_full_crawl_discovers_extracts_and_respects_rules(db, site, fetcher):
    inst, target = make_inst(db, site.base)
    run = run_crawl(db, target.id, fetcher=fetcher)
    assert run.status == "done", run.error
    people = _by_name(db)
    # discovered without being told the faculty URL
    assert {"Anita Rao", "Vikram Sethi", "Meera K. Iyer", "Rahul Deshpande", "Sana Qureshi"} <= set(people)
    # scholars (via sitemap + link), PDF staff list, historical page
    assert {"Priya Nair", "Arjun Menon", "Kavya Reddy"} <= set(people)
    assert {"Leela Fernandes", "Nikhil Joshi"} <= set(people)
    # robots.txt Disallow respected, tenders/login never extracted
    assert "Hidden Person" not in people and "Should Notbe Extracted" not in people
    priv = [p for p in db.scalars(select(CrawlPage)) if "/private/" in p.url]
    assert priv and all(not p.robots_allowed and not p.content_hash for p in priv)  # recorded as blocked, never downloaded
    # profile page merged into the same record (not a duplicate)
    a = people["Anita Rao"]
    assert a.orcid == "0000-0002-1825-0097" and a.official_email == "anita.rao@testinst.res.in"
    assert db.scalar(select(func.count()).select_from(Researcher).where(Researcher.name_key == "anita rao")) == 1
    # non-institutional e-mail is not stored
    assert people["Meera K. Iyer"].official_email is None
    # historical page -> category C, not current
    g = people["Gopal Krishnan"]
    assert g.verification == "C" and g.record_status == "historical"
    assert not any(x.is_current for x in g.affiliations)
    # every record keeps source evidence
    for r in people.values():
        assert r.primary_evidence and r.primary_evidence.url.startswith(site.base)
    # PhD module with supervisor linked to the supervisor's record
    pn = db.scalar(select(PhdRecord).join(Researcher, Researcher.id == PhdRecord.scholar_id).where(Researcher.full_name == "Priya Nair"))
    assert pn.status == "current" and pn.supervisor_id == a.id and pn.registration_year == 2022
    # classification with reasoning
    specs = {s.node.name: s for s in a.specialisations}
    assert "Monoclonal antibodies" in specs and "Cell culture" in specs and "Biotechnology" in specs
    assert "monoclonal" in specs["Monoclonal antibodies"].reasoning
    # role categories and PI flag
    vs = people["Vikram Sethi"]
    cur = next(x for x in vs.affiliations if x.is_current)
    assert cur.role_category == "lab_head" and cur.is_pi is True  # "Professor & Head of the Laboratory"
    assert run.researchers_created >= 13 and run.pages_blocked >= 1
    assert run.researchers_updated == 0  # first run: same person on list + profile page is not "updated"


def test_recrawl_skips_unchanged_and_detects_changes(db, site, fetcher):
    inst, target = make_inst(db, site.base)
    run_crawl(db, target.id, fetcher=fetcher)
    n1 = db.scalar(select(func.count()).select_from(Researcher))
    run2 = run_crawl(db, target.id, fetcher=fetcher)
    assert run2.pages_unchanged >= 5 and run2.researchers_created == 0
    assert db.scalar(select(func.count()).select_from(Researcher)) == n1
    # designation change + removed person on the faculty page
    html = (SITE / "people" / "faculty.html").read_text()
    html = html.replace("<p>Senior Scientist</p>", "<p>Principal Scientist</p>")
    start = html.index('<div class="card">\n  <h3>Dr. Sana Qureshi')
    html = html[:start] + html[html.index("</div>", start) + 6:]
    site.overrides["/people/faculty.html"] = html
    run3 = run_crawl(db, target.id, fetcher=fetcher)
    rd = _by_name(db)["Rahul Deshpande"]
    affs = sorted(rd.affiliations, key=lambda a: a.id)
    assert [a.designation for a in affs] == ["Senior Scientist", "Principal Scientist"]
    assert affs[0].is_current is False and affs[1].is_current is True  # history kept
    reasons = {(r.reason, r.entity_id) for r in db.scalars(select(ReviewItem))}
    assert ("designation_change", rd.id) in reasons
    sq = _by_name(db)["Sana Qureshi"]
    assert ("not_seen_on_source", sq.id) in reasons
    assert sq.record_status == "current"  # not silently changed; waits for review
    assert run3.report["designation_changes"] >= 1


def test_same_name_other_institution_is_flagged_not_merged(db, site, fetcher):
    inst, target = make_inst(db, site.base)
    run_crawl(db, target.id, fetcher=fetcher)
    other, _ = make_inst(db, "http://other.example", name="Other Fictional Institute", domain="other.res.in", short="OFI")
    ev = Evidence(url="http://other.example/people", source_type="official_site")
    db.add(ev)
    db.flush()
    r, status, dups = ingest_candidate(db, other, PersonCandidate(name="Anita Rao", designation="Professor"), ev)
    db.commit()
    assert status == "created" and dups == 1
    assert db.scalar(select(func.count()).select_from(Researcher).where(Researcher.name_key == "anita rao")) == 2
    d = db.scalar(select(DuplicateCandidate))
    assert "different institution" in d.reasons
    # curator merge keeps history and both affiliations
    keep = merge_researchers(db, d.a_id, d.b_id)
    db.commit()
    assert len(keep.affiliations) >= 2
    dropped = db.get(Researcher, d.b_id)
    assert dropped.merged_into_id == keep.id


def test_orcid_match_links_records_across_institutions(db):
    from app.models import Institution
    i1 = Institution(name="Inst One", domain="one.res.in")
    i2 = Institution(name="Inst Two", domain="two.res.in")
    db.add_all([i1, i2])
    db.flush()
    ev = Evidence(url="http://one/x", source_type="official_site")
    db.add(ev)
    db.flush()
    r1, s1, _ = ingest_candidate(db, i1, PersonCandidate(name="A. K. Sharma", orcid="0000-0002-1825-0097", designation="Scientist"), ev)
    r2, s2, _ = ingest_candidate(db, i2, PersonCandidate(name="Anil Kumar Sharma", orcid="0000-0002-1825-0097", designation="Professor"), ev)
    assert s1 == "created" and s2 == "updated" and r1.id == r2.id
    assert {a.institution_id for a in r1.affiliations} == {i1.id, i2.id}


def test_never_run_targets_are_not_auto_scheduled(db):
    from datetime import datetime, timedelta, timezone
    from app.models import CrawlTarget, Institution
    from app.worker import schedule_due
    inst = Institution(name="Sched Test Institute", short_name="STI", category="Other")
    db.add(inst)
    db.flush()
    t = CrawlTarget(institution_id=inst.id, start_url="https://example.invalid/", schedule="monthly")
    db.add(t)
    db.commit()
    assert schedule_due(db) == 0  # never run: waits for a person
    t.last_run_at = datetime.now(timezone.utc) - timedelta(days=31)
    t.next_run_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.commit()
    assert schedule_due(db) == 1  # after the first run, the schedule applies
