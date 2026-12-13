"""Researcher search: structured filters + natural-language query parsing with taxonomy synonyms.

Backed by SQL (works on PostgreSQL and SQLite). The interface is kept small so
it can be swapped for OpenSearch when the corpus grows (see blueprint G).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..models import (Affiliation, Institution, OrgUnit, PhdRecord, Researcher, ResearcherSpecialisation,
                      TaxonomyNode)
from .classify import expand_query_terms

STATES = ["Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
          "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
          "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
          "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh",
          "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry"]
AGENCIES = {"csir": "CSIR", "icmr": "ICMR", "icar": "ICAR", "dbt": "DBT / BRIC", "bric": "DBT / BRIC", "dae": "DAE",
            "dst": "DST", "iit": "IIT", "iits": "IIT", "iiser": "IISER", "iisers": "IISER", "aiims": "AIIMS",
            "central universit": "Central university", "government universit": "university"}
ROLE_WORDS = [
    (r"\b(ph\.?\s?d\.?\s+(scholars?|students?)|research scholars?|doctoral (students?|scholars?)|scholars)\b", ["phd_scholar", "jrf", "srf"]),
    (r"\b(principal investigators?|pis?)\b", ["principal_investigator", "lab_head", "__pi__"]),
    (r"\b(professors?|faculty)\b", ["professor", "associate_professor", "assistant_professor"]),
    (r"\b(scientists?)\b", ["permanent_scientist", "principal_scientist", "project_scientist", "research_director", "lab_head", "principal_investigator"]),
    (r"\b(post-?docs?|postdoctoral)\b", ["postdoc"]),
    (r"\b(research associates?)\b", ["research_associate"]),
    (r"\b(supervisors?|guides?)\b", ["__supervisor__"]),
]
STOP = set("""show all find list get give me any the a an of in on at for with who whom which are is were be being
working work works researching researches research researchers researcher conducting conduct involved involving
doing do people india indian across government govt universities university institutes institute labs laboratories
laboratory that those whose their and or from about related to into scientists scientist professors professor
phd ph.d scholars scholar students student principal investigators investigator pis pi supervisors supervisor
faculty fellows postdocs postdoctoral associates name names directory everyone everybody entire whole complete
database records record details please""".split())
_LONG_STOP = [w for w in STOP if len(w) >= 6]


def _is_filler(w: str) -> bool:
    """Stop word, or a likely misspelling of a long one ("reseacher", "scientsts")."""
    if w in STOP:
        return True
    if len(w) < 6:
        return False
    from rapidfuzz import fuzz
    return any(fuzz.ratio(w, s) >= 88 for s in _LONG_STOP)


@dataclass
class Query:
    text: str = ""
    topic: str | None = None
    states: list[str] = field(default_factory=list)
    city: str | None = None
    agency: str | None = None
    institution_id: int | None = None
    unit: str | None = None
    roles: list[str] = field(default_factory=list)
    pi_only: bool = False
    supervisors_only: bool = False
    node_id: int | None = None
    qualification: str | None = None
    keyword: str | None = None
    verification: str | None = None
    include_historical: bool = False
    entity: str = "researchers"  # researchers|laboratories


def parse_nl(text: str) -> Query:
    q = Query(text=text)
    t = " " + text.strip().rstrip("?.!") + " "
    low = t.lower()
    for s in STATES:
        if re.search(r"\b" + re.escape(s.lower()) + r"\b", low):
            q.states.append(s)
            low = low.replace(s.lower(), " ")
    for k, v in AGENCIES.items():
        if re.search(r"\b" + k, low):
            q.agency = v
            low = re.sub(r"\b" + k + r"\w*", " ", low)
            break
    for rx, roles in ROLE_WORDS:
        if re.search(rx, low):
            if "__pi__" in roles:
                q.pi_only = True
            elif "__supervisor__" in roles:
                q.supervisors_only = True
            else:
                q.roles = roles
            break
    if re.search(r"\b(laboratories|labs?)\b", low) and not q.roles:
        q.entity = "laboratories"
    words = [w for w in re.findall(r"[a-z0-9][a-z0-9\-\.]*", low) if not _is_filler(w)]
    topic = " ".join(words).strip()
    q.topic = topic or None
    return q


def _base(db: Session, q: Query):
    stmt = (select(Researcher).join(Affiliation, Affiliation.researcher_id == Researcher.id)
            .join(Institution, Institution.id == Affiliation.institution_id)
            .where(Researcher.merged_into_id.is_(None), Researcher.suppressed.is_(False)))
    if not q.include_historical:
        stmt = stmt.where(Affiliation.is_current.is_(True), Researcher.record_status != "historical")
    if q.states:
        stmt = stmt.where(Institution.state.in_(q.states))
    if q.city:
        stmt = stmt.where(func.lower(Institution.city) == q.city.lower())
    if q.agency:
        a = q.agency
        if a in ("IIT", "IISER", "AIIMS"):
            stmt = stmt.where(or_(Institution.category.ilike(f"%{a}%"), Institution.name.ilike(f"%{'Indian Institute of Technology' if a == 'IIT' else 'Science Education and Research' if a == 'IISER' else 'All India Institute'}%")))
        elif a in ("Central university", "university"):
            stmt = stmt.where(Institution.category.ilike(f"%{a}%"))
        else:
            stmt = stmt.where(Institution.agency == a)
    if q.institution_id:
        stmt = stmt.where(Institution.id == q.institution_id)
    if q.unit:
        stmt = stmt.join(OrgUnit, OrgUnit.id == Affiliation.unit_id).where(OrgUnit.name.ilike(f"%{q.unit}%"))
    if q.roles:
        stmt = stmt.where(Affiliation.role_category.in_(q.roles))
    if q.pi_only:
        stmt = stmt.where(or_(Affiliation.is_pi.is_(True), Affiliation.role_category.in_(["principal_investigator", "lab_head"])))
    if q.supervisors_only:
        stmt = stmt.where(Researcher.id.in_(select(PhdRecord.supervisor_id).where(PhdRecord.supervisor_id.is_not(None))))
    if q.qualification:
        stmt = stmt.where(Researcher.highest_qualification.ilike(q.qualification))
    if q.verification:
        stmt = stmt.where(Researcher.verification == q.verification)
    if q.node_id:
        stmt = stmt.where(Researcher.id.in_(select(ResearcherSpecialisation.researcher_id).where(
            ResearcherSpecialisation.node_id.in_(_subtree(db, q.node_id)))))
    return stmt


def _subtree(db: Session, node_id: int) -> list[int]:
    ids, frontier = [node_id], [node_id]
    while frontier:
        kids = db.scalars(select(TaxonomyNode.id).where(TaxonomyNode.parent_id.in_(frontier))).all()
        ids += kids
        frontier = kids
    return ids


def search_researchers(db: Session, q: Query, page: int = 1, size: int = 25, cap: int = 5000):
    stmt = _base(db, q)
    terms, node_ids = [], []
    topic = q.topic or q.keyword
    if topic:
        terms, node_ids = expand_query_terms(db, topic)
        terms = terms[:30]
        conds = [Researcher.research_interests.ilike(f"%{t}%") for t in terms]
        conds += [Researcher.full_name.ilike(f"%{topic}%"),
                  Researcher.id.in_(select(PhdRecord.scholar_id).where(or_(
                      *[PhdRecord.topic.ilike(f"%{t}%") for t in terms], *[PhdRecord.thesis_title.ilike(f"%{t}%") for t in terms])))]
        if node_ids:
            conds.append(Researcher.id.in_(select(ResearcherSpecialisation.researcher_id)
                                           .where(ResearcherSpecialisation.node_id.in_(node_ids))))
        stmt = stmt.where(or_(*conds))
    # Postgres cannot DISTINCT rows with JSON columns: de-duplicate on the id, then load the rows.
    ids = stmt.with_only_columns(Researcher.id).distinct()
    stmt = select(Researcher).where(Researcher.id.in_(ids)).options(selectinload(Researcher.affiliations).selectinload(Affiliation.institution),
                                   selectinload(Researcher.affiliations).selectinload(Affiliation.unit),
                                   selectinload(Researcher.specialisations).selectinload(ResearcherSpecialisation.node),
                                   selectinload(Researcher.primary_evidence))
    rows = db.scalars(stmt.limit(cap)).unique().all()
    scored = []
    for r in rows:
        s = r.confidence
        why = []
        if topic:
            txt = (r.research_interests or "").lower() + " " + " ".join(
                (p.topic or "") + " " + (p.thesis_title or "") for p in db.scalars(select(PhdRecord).where(PhdRecord.scholar_id == r.id))).lower()
            hit_terms = [t for t in terms if t in txt]
            spec_hits = [sp for sp in r.specialisations if sp.node_id in node_ids]
            s += 1.5 * len(hit_terms[:5]) + sum(sp.score for sp in spec_hits)
            if hit_terms:
                why.append("documented research mentions " + ", ".join(hit_terms[:4]))
            if spec_hits:
                why.append("classified as " + ", ".join(sorted({sp.node.name for sp in spec_hits})[:3]))
        scored.append((s, r, why))
    scored.sort(key=lambda x: (-x[0], x[1].full_name))
    total = len(scored)
    start = (page - 1) * size
    return total, scored[start:start + size], {"terms": terms[:12], "node_ids": node_ids}


def search_laboratories(db: Session, q: Query, limit: int = 100):
    total, hits, meta = search_researchers(db, q, page=1, size=5000)
    labs: dict[tuple[int, int | None], dict] = {}
    for s, r, why in hits:
        for a in r.affiliations:
            if not a.is_current:
                continue
            key = (a.institution_id, a.unit_id)
            d = labs.setdefault(key, {"institution": a.institution.name, "institution_id": a.institution_id,
                                      "unit": a.unit.name if a.unit else None, "unit_kind": a.unit.kind if a.unit else None,
                                      "state": a.institution.state, "researchers": 0, "score": 0.0})
            d["researchers"] += 1
            d["score"] += s
    return sorted(labs.values(), key=lambda d: -d["score"])[:limit], meta
