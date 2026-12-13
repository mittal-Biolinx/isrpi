"""Directory layer API: institutions, units, researchers, PhD scholars, taxonomy, sources."""
from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import serializers as S
from ..db import get_db
from ..models import (Affiliation, CrawlTarget, DataSource, Institution, OrgUnit, PhdRecord, Researcher,
                      ResearcherSpecialisation, TaxonomyNode, User)
from ..security import audit, require
from ..services.crawler.discovery import registrable

router = APIRouter(prefix="/api", tags=["directory"])

R_OPTS = (selectinload(Researcher.affiliations).selectinload(Affiliation.institution),
          selectinload(Researcher.affiliations).selectinload(Affiliation.unit),
          selectinload(Researcher.affiliations).selectinload(Affiliation.evidence),
          selectinload(Researcher.specialisations).selectinload(ResearcherSpecialisation.node),
          selectinload(Researcher.primary_evidence))


# ------------------------------------------------------------ institutions
class InstitutionIn(BaseModel):
    name: str
    short_name: str = ""
    parent_id: int | None = None
    category: str = ""
    agency: str = ""
    ministry: str = ""
    website: str = ""
    city: str = ""
    state: str = ""
    pincode: str = ""
    address: str = ""
    disciplines: list[str] = []
    directory_url: str = ""
    official_contact: str = ""
    source_url: str = ""
    register_crawl: bool = True
    schedule: str = "monthly"


@router.get("/institutions")
def list_institutions(q: str | None = None, agency: str | None = None, state: str | None = None,
                      category: str | None = None, pilot: bool | None = None, page: int = 1, size: int = Query(50, le=200),
                      db: Session = Depends(get_db), user: User = Depends(require("read"))):
    stmt = select(Institution).where(Institution.category != "Agency / ministry")
    if q:
        stmt = stmt.where(or_(Institution.name.ilike(f"%{q}%"), Institution.short_name.ilike(f"%{q}%"), Institution.city.ilike(f"%{q}%")))
    if agency:
        stmt = stmt.where(Institution.agency == agency)
    if state:
        stmt = stmt.where(Institution.state == state)
    if category:
        stmt = stmt.where(Institution.category.ilike(f"%{category}%"))
    if pilot is not None:
        stmt = stmt.where(Institution.is_pilot.is_(pilot))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Institution.pilot_rank.is_(None), Institution.pilot_rank, Institution.name)
                      .offset((page - 1) * size).limit(size)).all()
    ids = [i.id for i in rows]
    counts = dict(db.execute(select(Affiliation.institution_id, func.count(func.distinct(Affiliation.researcher_id)))
                             .where(Affiliation.institution_id.in_(ids), Affiliation.is_current.is_(True))
                             .group_by(Affiliation.institution_id)).all())
    units = dict(db.execute(select(OrgUnit.institution_id, func.count()).where(OrgUnit.institution_id.in_(ids))
                            .group_by(OrgUnit.institution_id)).all())
    return {"total": total, "items": [S.institution(i, {"researchers": counts.get(i.id, 0), "units": units.get(i.id, 0)}) for i in rows]}


@router.get("/institutions/{iid}")
def get_institution(iid: int, db: Session = Depends(get_db), user: User = Depends(require("read"))):
    i = db.get(Institution, iid)
    if not i:
        raise HTTPException(404)
    children = db.scalars(select(Institution).where(Institution.parent_id == iid)).all()
    units = db.scalars(select(OrgUnit).where(OrgUnit.institution_id == iid).order_by(OrgUnit.kind, OrgUnit.name)).all()
    targets = db.scalars(select(CrawlTarget).where(CrawlTarget.institution_id == iid)).all()
    n = db.scalar(select(func.count(func.distinct(Affiliation.researcher_id))).where(
        Affiliation.institution_id == iid, Affiliation.is_current.is_(True)))
    parent = db.get(Institution, i.parent_id) if i.parent_id else None
    return {**S.institution(i, {"researchers": n}), "parent": S.institution(parent) if parent else None,
            "children": [S.institution(c) for c in children],
            "units": [{"id": u.id, "kind": u.kind, "name": u.name, "url": u.url} for u in units],
            "crawl_targets": [S.crawl_target(t) for t in targets]}


@router.post("/institutions")
def create_institution(body: InstitutionIn, db: Session = Depends(get_db), user: User = Depends(require("curate"))):
    domain = registrable(urlsplit(body.website).netloc) if body.website else ""
    if domain and db.scalar(select(Institution).where(Institution.domain == domain, Institution.name == body.name)):
        raise HTTPException(409, "Institution with this name and domain already exists")
    data = body.model_dump(exclude={"register_crawl", "schedule"})
    i = Institution(**data, domain=domain)
    db.add(i)
    db.flush()
    if body.register_crawl and body.website:
        db.add(CrawlTarget(institution_id=i.id, start_url=body.website,
                           seed_urls=[body.directory_url] if body.directory_url else [], schedule=body.schedule))
    audit(db, user, "institution.create", "institution", i.id, name=i.name)
    db.commit()
    return S.institution(i)


@router.patch("/institutions/{iid}")
def update_institution(iid: int, body: dict, db: Session = Depends(get_db), user: User = Depends(require("curate"))):
    i = db.get(Institution, iid)
    if not i:
        raise HTTPException(404)
    allowed = {"name", "short_name", "parent_id", "category", "agency", "ministry", "website", "city", "state",
               "pincode", "address", "disciplines", "directory_url", "official_contact", "ror_id", "access_note"}
    changes = {}
    for k, v in body.items():
        if k in allowed:
            changes[k] = {"old": getattr(i, k), "new": v}
            setattr(i, k, v)
    if "website" in body:
        i.domain = registrable(urlsplit(i.website).netloc)
    audit(db, user, "institution.update", "institution", iid, changes=changes)
    db.commit()
    return S.institution(i)


@router.get("/units")
def list_units(kind: str | None = None, institution_id: int | None = None, q: str | None = None,
               page: int = 1, size: int = Query(50, le=200), db: Session = Depends(get_db), user: User = Depends(require("read"))):
    stmt = select(OrgUnit, Institution).join(Institution)
    if kind:
        stmt = stmt.where(OrgUnit.kind == kind)
    if institution_id:
        stmt = stmt.where(OrgUnit.institution_id == institution_id)
    if q:
        stmt = stmt.where(OrgUnit.name.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(OrgUnit.name).offset((page - 1) * size).limit(size)).all()
    ids = [u.id for u, _ in rows]
    counts = dict(db.execute(select(Affiliation.unit_id, func.count()).where(Affiliation.unit_id.in_(ids), Affiliation.is_current.is_(True)).group_by(Affiliation.unit_id)).all())
    return {"total": total, "items": [{"id": u.id, "kind": u.kind, "name": u.name, "url": u.url, "institution_id": i.id,
                                       "institution": i.name, "state": i.state, "researchers": counts.get(u.id, 0)} for u, i in rows]}


# ------------------------------------------------------------ researchers
@router.get("/researchers")
def list_researchers(role: str | None = Query(None, description="comma separated role categories"),
                     institution_id: int | None = None, state: str | None = None, agency: str | None = None,
                     verification: str | None = None, status: str | None = None, q: str | None = None,
                     pi: bool | None = None, demo: bool | None = None, page: int = 1, size: int = Query(25, le=200),
                     db: Session = Depends(get_db), user: User = Depends(require("read"))):
    stmt = (select(Researcher).join(Affiliation, Affiliation.researcher_id == Researcher.id)
            .join(Institution, Institution.id == Affiliation.institution_id)
            .where(Researcher.merged_into_id.is_(None), Researcher.suppressed.is_(False)))
    if status:
        stmt = stmt.where(Researcher.record_status == status)
    if role:
        stmt = stmt.where(Affiliation.role_category.in_(role.split(",")), Affiliation.is_current.is_(True))
    if pi:
        stmt = stmt.where(or_(Affiliation.is_pi.is_(True), Affiliation.role_category.in_(["principal_investigator", "lab_head"])))
    if institution_id:
        stmt = stmt.where(Affiliation.institution_id == institution_id)
    if state:
        stmt = stmt.where(Institution.state == state)
    if agency:
        stmt = stmt.where(Institution.agency == agency)
    if verification:
        stmt = stmt.where(Researcher.verification == verification)
    if demo is not None:
        stmt = stmt.where(Researcher.is_demo.is_(demo))
    if q:
        stmt = stmt.where(or_(Researcher.full_name.ilike(f"%{q}%"), Researcher.research_interests.ilike(f"%{q}%")))
    # Postgres cannot DISTINCT rows with JSON columns: de-duplicate on the id, then load the rows.
    ids = stmt.with_only_columns(Researcher.id).distinct()
    total = db.scalar(select(func.count()).select_from(ids.subquery()))
    rows = db.scalars(select(Researcher).where(Researcher.id.in_(ids)).options(*R_OPTS).order_by(Researcher.full_name).offset((page - 1) * size).limit(size)).unique().all()
    return {"total": total, "items": [S.researcher_brief(r) for r in rows]}


@router.get("/researchers/{rid}")
def get_researcher(rid: int, db: Session = Depends(get_db), user: User = Depends(require("read"))):
    r = db.scalar(select(Researcher).where(Researcher.id == rid).options(*R_OPTS))
    if not r or r.suppressed:
        raise HTTPException(404)
    phd = db.scalars(select(PhdRecord).where(PhdRecord.scholar_id == rid)).all()
    sup = db.scalars(select(PhdRecord).where(PhdRecord.supervisor_id == rid)).all()
    d = S.researcher_full(r, phd, sup)
    if r.merged_into_id:
        d["merged_into_id"] = r.merged_into_id
    return d


@router.patch("/researchers/{rid}")
def update_researcher(rid: int, body: dict, db: Session = Depends(get_db), user: User = Depends(require("curate"))):
    r = db.get(Researcher, rid)
    if not r:
        raise HTTPException(404)
    allowed = {"full_name", "research_interests", "keywords", "orcid", "scholar_url", "profile_url", "official_email",
               "highest_qualification", "phd_status", "record_status", "employment_status", "verification"}
    changes = {}
    for k, v in body.items():
        if k in allowed:
            changes[k] = {"old": getattr(r, k), "new": v}
            setattr(r, k, v)
    if body.get("verification") == "A":
        from datetime import datetime, timezone
        r.last_verified_at = datetime.now(timezone.utc)
    audit(db, user, "researcher.update", "researcher", rid, changes=changes)
    db.commit()
    return {"ok": True, "changes": changes}


@router.get("/phd")
def list_phd(status: str | None = None, institution_id: int | None = None, q: str | None = None,
             supervisor: str | None = None, page: int = 1, size: int = Query(25, le=200),
             db: Session = Depends(get_db), user: User = Depends(require("read"))):
    stmt = select(PhdRecord).join(Researcher, Researcher.id == PhdRecord.scholar_id).where(Researcher.suppressed.is_(False))
    if status:
        stmt = stmt.where(PhdRecord.status == status)
    if institution_id:
        stmt = stmt.where(PhdRecord.institution_id == institution_id)
    if q:
        stmt = stmt.where(or_(Researcher.full_name.ilike(f"%{q}%"), PhdRecord.topic.ilike(f"%{q}%"), PhdRecord.thesis_title.ilike(f"%{q}%")))
    if supervisor:
        stmt = stmt.where(PhdRecord.supervisor_name.ilike(f"%{supervisor}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Researcher.full_name).offset((page - 1) * size).limit(size)).all()
    return {"total": total, "items": [S.phd_record(p) for p in rows]}


# ------------------------------------------------------------ taxonomy & sources
@router.get("/taxonomy")
def taxonomy(db: Session = Depends(get_db), user: User = Depends(require("read"))):
    nodes = db.scalars(select(TaxonomyNode).order_by(TaxonomyNode.name)).all()
    counts = dict(db.execute(select(ResearcherSpecialisation.node_id, func.count()).group_by(ResearcherSpecialisation.node_id)).all())
    by_parent: dict = {}
    for n in nodes:
        by_parent.setdefault(n.parent_id, []).append(n)

    def tree(pid):
        return [{"id": n.id, "slug": n.slug, "name": n.name, "synonyms": n.synonyms, "researchers": counts.get(n.id, 0),
                 "children": tree(n.id)} for n in by_parent.get(pid, [])]
    return tree(None)


class NodeIn(BaseModel):
    name: str
    parent_id: int | None = None
    synonyms: list[str] = []


@router.post("/taxonomy")
def add_node(body: NodeIn, db: Session = Depends(get_db), user: User = Depends(require("curate"))):
    from ..seed.taxonomy import slugify
    parent = db.get(TaxonomyNode, body.parent_id) if body.parent_id else None
    slug = (parent.slug + "-" if parent else "") + slugify(body.name)
    if db.scalar(select(TaxonomyNode).where(TaxonomyNode.slug == slug)):
        raise HTTPException(409, "exists")
    n = TaxonomyNode(name=body.name, slug=slug, parent_id=body.parent_id, synonyms=[s.lower() for s in body.synonyms])
    db.add(n)
    audit(db, user, "taxonomy.add", "taxonomy", slug)
    db.commit()
    return {"id": n.id, "slug": n.slug}


@router.get("/sources")
def sources(db: Session = Depends(get_db), user: User = Depends(require("read"))):
    return [{k: getattr(s, k) for k in ("id", "key", "name", "organisation", "url", "data", "access", "api", "bulk",
                                        "crawl_restrictions", "license", "update_frequency", "record_count",
                                        "count_note", "status", "evidence", "commercial_use_allowed", "checked_on")}
            for s in db.scalars(select(DataSource).order_by(DataSource.id))]
