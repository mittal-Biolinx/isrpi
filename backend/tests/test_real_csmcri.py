"""Regression test built from the real structure of CSIR-CSMCRI pages (www.csmcri.res.in, read 2026-12-13;
publications removed). The team page lists names only; each scientist's e-mail and office phone are on their
own profile page, which repeats the name in title, heading and contact box."""
from pathlib import Path

from sqlalchemy import select

from app.models import Researcher
from app.services.crawler.discovery import classify_page
from app.services.crawler.engine import run_crawl

from .conftest import make_inst

FX = Path(__file__).parent / "fixtures" / "csmcri"


def test_profile_page_with_repeated_name_is_a_profile():
    for f, email, phone in [("node-4307.html", "smaiti@csmcri.res.in", "6950 / 2567760"),
                            ("node-3111.html", "veeragurunathan@csmcri.res.in", "241422")]:
        pc = classify_page((FX / f).read_text(), "https://www.csmcri.res.in/node/1")
        assert pc.page_type == "profile", (f, pc.signals)
    assert classify_page((FX / "our-team.html").read_text(), "https://www.csmcri.res.in/our-team").page_type == "directory"


def test_crawl_follows_team_page_to_profiles_and_keeps_contacts(db, site, fetcher):
    home = '<html><head><title>CSIR-CSMCRI</title></head><body><a href="/our-team">Our Team</a></body></html>'
    site.overrides.update({"/": home, "/our-team": (FX / "our-team.html").read_text(),
                           "/node/4307": (FX / "node-4307.html").read_text(),
                           "/node/3111": (FX / "node-3111.html").read_text()})
    inst, target = make_inst(db, site.base, domain="csmcri.res.in")
    run = run_crawl(db, target.id, fetcher=fetcher)
    assert run.status == "done", run.error
    people = {r.full_name: r for r in db.scalars(select(Researcher))}
    sm, vv = people["Subarna Maiti"], people["V. Veeragurunathan"]
    assert sm.official_email == "smaiti@csmcri.res.in" and sm.official_phone == "6950 / 2567760"
    assert vv.official_email == "veeragurunathan@csmcri.res.in" and vv.official_phone == "241422"
    # one record per scientist: team-page entry and profile page merged, not duplicated
    assert sum(1 for r in people.values() if "maiti" in r.full_name.lower()) == 1
