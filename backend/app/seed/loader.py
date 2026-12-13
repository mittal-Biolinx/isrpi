"""Load reference data: pilot institutions, data-source inventory, taxonomy, commercial mapping, admin user.

Run: ``python -m app.seed.loader`` (idempotent).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import SessionLocal, init_db
from ..models import (BxProductCategory, BxResearchMapping, BxTerritory, CrawlTarget, DataSource, Institution,
                      TaxonomyNode, User)
from ..security import hash_password
from ..services.crawler.discovery import registrable
from .commercial import MAPPINGS, PRODUCT_CATEGORIES, TERRITORIES
from .taxonomy import TAXONOMY, slugify

SEED_DIR = Path(os.getenv("ISRIP_SEED_DIR") or Path(__file__).resolve().parents[3] / "data" / "seed")

AGENCY_MINISTRY = {
    "CSIR": "Ministry of Science and Technology (DSIR)", "ICMR": "Ministry of Health and Family Welfare (DHR)",
    "DBT / BRIC": "Ministry of Science and Technology (DBT)", "ICAR": "Ministry of Agriculture and Farmers Welfare (DARE)",
    "DAE": "Department of Atomic Energy", "DST": "Ministry of Science and Technology (DST)",
    "Ministry of Education": "Ministry of Education", "Ministry of Education (UGC)": "Ministry of Education",
}
COMMERCIAL_OK = {"openalex", "crossref", "pubmed", "ror", "institution_sites", "csir_labs", "icmr_institutes", "bric", "icar", "dae"}


def load_taxonomy(db: Session):
    for top, (syn, subs) in TAXONOMY.items():
        slug = slugify(top)
        node = db.scalar(select(TaxonomyNode).where(TaxonomyNode.slug == slug))
        if not node:
            node = TaxonomyNode(slug=slug, name=top, synonyms=syn)
            db.add(node)
            db.flush()
        else:
            node.synonyms = syn
        for sub, ssyn in subs.items():
            sslug = f"{slug}-{slugify(sub)}"
            child = db.scalar(select(TaxonomyNode).where(TaxonomyNode.slug == sslug))
            if not child:
                db.add(TaxonomyNode(slug=sslug, name=sub, synonyms=ssyn, parent_id=node.id))
            else:
                child.synonyms = ssyn


def load_institutions(db: Session, path: Path | None = None, register_targets: bool = True) -> int:
    path = path or SEED_DIR / "pilot_institutions.json"
    rows = json.loads(path.read_text())
    agencies: dict[str, Institution] = {}
    n = 0
    for r in rows:
        parent_name = r["parent"]
        if parent_name not in agencies:
            p = db.scalar(select(Institution).where(Institution.name == parent_name, Institution.category == "Agency / ministry"))
            if not p:
                p = Institution(name=parent_name, short_name=parent_name, category="Agency / ministry", agency=parent_name,
                                ministry=AGENCY_MINISTRY.get(parent_name, ""))
                db.add(p)
                db.flush()
            agencies[parent_name] = p
        inst = db.scalar(select(Institution).where(Institution.short_name == r["short"]))
        if not inst:
            inst = Institution(short_name=r["short"])
            db.add(inst)
            n += 1
        inst.name, inst.parent_id = r["name"], agencies[parent_name].id
        inst.category, inst.agency = r["category"], parent_name
        inst.ministry = AGENCY_MINISTRY.get(parent_name, "")
        inst.website, inst.city, inst.state = r["website"], r["city"], r["state"]
        inst.domain = registrable(urlsplit(r["website"]).netloc)
        inst.disciplines = [x.strip() for x in r["focus"].split(";") if x.strip()]
        inst.directory_url = r.get("people_page", "")
        inst.source_url = r["evidence"]
        inst.is_pilot, inst.pilot_rank = True, r["rank"]
        inst.access_note = r.get("access_note", "")
        db.flush()
        existing = db.scalar(select(CrawlTarget).where(CrawlTarget.institution_id == inst.id))
        if existing and r["website"].startswith("https://") and existing.start_url == "http://" + r["website"][8:]:
            existing.start_url = r["website"]  # corrected to https in the seed list
        if existing and existing.max_pages == 200 and settings.crawl_max_pages_default > 200:
            existing.max_pages = settings.crawl_max_pages_default  # old default raised: profiles need more pages
        if existing and r.get("people_page") and not existing.seed_urls:
            existing.seed_urls = [r["people_page"]]  # newly verified people page: add without touching settings
        if register_targets and not existing:
            db.add(CrawlTarget(institution_id=inst.id, start_url=r["website"],
                               seed_urls=[r["people_page"]] if r.get("people_page") else [],
                               schedule="monthly", max_pages=settings.crawl_max_pages_default,
                               active=not r.get("access_note", "").lower().startswith(("homepage served", "robots.txt could not"))))
    return n


def load_sources(db: Session):
    for s in json.loads((SEED_DIR / "data_sources.json").read_text()):
        ds = db.scalar(select(DataSource).where(DataSource.key == s["key"])) or DataSource(key=s["key"])
        for k, v in s.items():
            if hasattr(ds, k):
                setattr(ds, k, v)
        ds.commercial_use_allowed = s["key"] in COMMERCIAL_OK
        db.add(ds)


def load_commercial(db: Session):
    cats = {}
    for name, desc in PRODUCT_CATEGORIES.items():
        c = db.scalar(select(BxProductCategory).where(BxProductCategory.name == name)) or BxProductCategory(name=name)
        c.description = desc
        db.add(c)
        db.flush()
        cats[name] = c
    if not db.scalar(select(BxResearchMapping)):
        for activity, slug, terms, products, app in MAPPINGS:
            for p in products:
                db.add(BxResearchMapping(activity=activity, taxonomy_slug=slug, trigger_terms=terms,
                                         product_category_id=cats[p].id, application=app))
    for name, states in TERRITORIES.items():
        t = db.scalar(select(BxTerritory).where(BxTerritory.name == name)) or BxTerritory(name=name)
        t.states = states
        db.add(t)


def ensure_admin(db: Session):
    if not db.scalar(select(User)):
        db.add(User(email=settings.bootstrap_admin_email, name="Administrator", role="admin",
                    password_hash=hash_password(settings.bootstrap_admin_password)))


def seed_all(db: Session):
    load_taxonomy(db)
    load_sources(db)
    load_institutions(db)
    load_commercial(db)
    ensure_admin(db)
    db.commit()


if __name__ == "__main__":
    import sys
    try:
        init_db()
        with SessionLocal() as s:
            seed_all(s)
    except Exception as e:  # make the first-start failure readable for non-developers
        print("\nISRIP COULD NOT START.", file=sys.stderr)
        msg = str(e).lower()
        if "password authentication failed" in msg:
            print("The database password does not match. If you changed POSTGRES_PASSWORD in .env after the first start,\n"
                  "run:  docker compose down -v   then:  docker compose up -d --build", file=sys.stderr)
        elif "could not translate host" in msg or "connection refused" in msg:
            print("The database is not reachable yet. Run:  docker compose up -d   again in a minute.", file=sys.stderr)
        print(f"Technical detail: {type(e).__name__}: {e}\n", file=sys.stderr)
        raise SystemExit(1)
    print("seeded")
