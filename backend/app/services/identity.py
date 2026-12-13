"""Researcher identity matching, ingestion and duplicate detection.

Rules (conservative by design - records are never merged on name alone):
  1. Same valid ORCID                                   -> same person
  2. Same official e-mail                               -> same person
  3. Same institution + identical normalised name       -> same person (update)
  4. Same institution + compatible name (initials)      -> new record + duplicate candidate for review
  5. Different institution + same/similar name          -> new record + duplicate candidate for review
Merges only happen through the review queue (``merge_researchers``), which
keeps the losing record (merged_into_id) and moves its affiliations/evidence.
"""
from __future__ import annotations

from datetime import datetime, timezone

from rapidfuzz import fuzz
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..models import (Affiliation, DuplicateCandidate, Evidence, Institution, OrgUnit, PhdRecord, Researcher,
                      ReviewItem)
from .extraction.heuristic import PersonCandidate
from .text import (official_email_ok, classify_designation, clean_name, email_on_domain, highest_qualification, is_pi_designation,
                   name_key, name_tokens)


def now():
    return datetime.now(timezone.utc)


def names_compatible(a: str, b: str) -> bool:
    """True when token lists agree allowing initials, e.g. 'A K Sharma' ~ 'Anil Kumar Sharma'."""
    ta, tb = name_tokens(a), name_tokens(b)
    if not ta or not tb:
        return False
    if ta[-1] != tb[-1] and ta[0] != tb[0]:
        # surname must match (either order convention)
        return False
    short, long_ = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    j = 0
    for t in short:
        while j < len(long_) and not (long_[j] == t or (len(t) == 1 and long_[j].startswith(t)) or (len(long_[j]) == 1 and t.startswith(long_[j]))):
            j += 1
        if j == len(long_):
            return False
        j += 1
    return True


def name_similarity(a: str, b: str) -> float:
    return fuzz.token_sort_ratio(name_key(a), name_key(b)) / 100.0


def confidence_for(c: PersonCandidate, inst: Institution, source_type: str) -> float:
    s = {"official_site": 0.5, "api": 0.5, "pdf": 0.4, "manual": 0.6, "demo": 0.1}.get(source_type, 0.3)
    if c.designation:
        s += 0.1
    if c.email and email_on_domain(c.email, inst.domain):
        s += 0.12
    if c.research_interests:
        s += 0.08
    if c.profile_url:
        s += 0.05
    if c.orcid:
        s += 0.1
    if c.method == "llm" and not c.snippet:
        s -= 0.15
    return round(max(0.05, min(0.95, s)), 2)


def get_or_create_unit(db: Session, inst: Institution, name: str | None, kind: str = "department", url: str = "") -> OrgUnit | None:
    if not name:
        return None
    name = name.strip()[:300]
    u = db.scalar(select(OrgUnit).where(OrgUnit.institution_id == inst.id, OrgUnit.kind == kind, OrgUnit.name == name))
    if not u:
        u = OrgUnit(institution_id=inst.id, kind=kind, name=name, url=url, source_url=url)
        db.add(u)
        db.flush()
    return u


def _flag_duplicate(db: Session, a: int, b: int, score: float, reasons: list[str]) -> bool:
    lo, hi = sorted((a, b))
    if db.scalar(select(DuplicateCandidate).where(DuplicateCandidate.entity == "researcher",
                                                   DuplicateCandidate.a_id == lo, DuplicateCandidate.b_id == hi)):
        return False
    db.add(DuplicateCandidate(entity="researcher", a_id=lo, b_id=hi, score=round(score, 3), reasons=reasons))
    return True


def find_match(db: Session, inst: Institution, c: PersonCandidate) -> tuple[Researcher | None, list[tuple[Researcher, float, list[str]]]]:
    """Return (definite match, possible duplicates)."""
    if c.orcid:
        r = db.scalar(select(Researcher).where(Researcher.orcid == c.orcid, Researcher.merged_into_id.is_(None)))
        if r:
            return r, []
    if c.email:
        r = db.scalar(select(Researcher).where(Researcher.official_email == c.email.lower(), Researcher.merged_into_id.is_(None)))
        if r:
            return r, []
    key = name_key(c.name)
    toks = key.split()
    if not toks:
        return None, []
    surname = toks[-1]
    pool = db.scalars(select(Researcher).where(
        Researcher.merged_into_id.is_(None),
        or_(Researcher.name_key == key, Researcher.name_key.like(f"% {surname}"), Researcher.name_key.like(f"{toks[0]} %")))).all()
    possible = []
    for r in pool:
        same_inst = any(a.institution_id == inst.id for a in r.affiliations)
        if same_inst and r.name_key == key:
            return r, []
        sim = name_similarity(r.full_name, c.name)
        compat = names_compatible(r.full_name, c.name)
        if r.name_key == key or compat or sim >= 0.9:
            reasons = []
            if r.name_key == key:
                reasons.append("identical normalised name")
            elif compat:
                reasons.append("compatible name (initials)")
            else:
                reasons.append(f"similar name ({sim:.2f})")
            reasons.append("same institution" if same_inst else "different institution")
            score = (0.6 if r.name_key == key else 0.45 if compat else 0.35) + (0.3 if same_inst else 0.0)
            possible.append((r, score, reasons))
    return None, possible


def ingest_candidate(db: Session, inst: Institution, c: PersonCandidate, ev: Evidence,
                     source_type: str = "official_site", historical: bool = False) -> tuple[Researcher, str, int]:
    """Create or update a researcher from a candidate. Returns (researcher, 'created'|'updated', dup_flags)."""
    display, hon = clean_name(c.name)
    c.name = display or c.name
    email = c.email.lower() if c.email else None
    # Only institutional e-mails: the institution's own domain or an Indian government/academic domain
    # (e.g. csir.res.in for CSIR labs). Free-mail addresses are treated as personal and dropped.
    if email and not official_email_ok(email, inst.domain):
        email = None
    c.email = email
    match, possible = find_match(db, inst, c)
    unit = get_or_create_unit(db, inst, c.department)
    role = "phd_scholar" if c.is_scholar and classify_designation(c.designation) in ("other", "phd_scholar") else classify_designation(c.designation)
    conf = confidence_for(c, inst, source_type)
    t = now()
    dup_flags = 0
    if match is None:
        r = Researcher(full_name=c.name, name_key=name_key(c.name), name_variants=[c.name], honorific=c.honorific or hon,
                       qualifications=c.qualifications, highest_qualification=highest_qualification(c.qualifications),
                       phd_status=("completed" if "phd" in c.qualifications else ("pursuing" if role == "phd_scholar" else None)),
                       research_interests=c.research_interests, orcid=c.orcid, scholar_url=c.scholar_url,
                       profile_url=c.profile_url, official_email=email, official_phone=c.phone, confidence=conf,
                       verification="C" if historical else "B",
                       record_status="historical" if historical else "current",
                       last_verified_at=t, last_seen_at=t, primary_evidence_id=ev.id)
        db.add(r)
        db.flush()
        r.affiliations.append(Affiliation(institution_id=inst.id, unit_id=unit.id if unit else None,
                           designation=c.designation, role_category=role, is_pi=is_pi_designation(c.designation),
                           is_current=not historical, valid_from=None, evidence_id=ev.id, last_seen_at=t))
        for other, score, reasons in possible:
            dup_flags += _flag_duplicate(db, other.id, r.id, score, reasons)
        if dup_flags:
            db.add(ReviewItem(entity="researcher", entity_id=r.id, reason="duplicate",
                              detail={"candidates": [o.id for o, _, _ in possible]}))
        if conf < 0.5:
            db.add(ReviewItem(entity="researcher", entity_id=r.id, reason="low_confidence", detail={"confidence": conf}))
        status = "created"
    else:
        r = match
        if c.name not in (r.name_variants or []):
            r.name_variants = list(r.name_variants or []) + [c.name]
        changes = {}
        for fld, val in (("research_interests", c.research_interests), ("orcid", c.orcid), ("scholar_url", c.scholar_url),
                         ("profile_url", c.profile_url), ("official_email", email),
                         ("official_phone", c.phone)):
            if val and getattr(r, fld) != val:
                if getattr(r, fld) and r.verification == "A":
                    changes[fld] = {"old": getattr(r, fld), "new": val}
                else:
                    setattr(r, fld, val)
        if c.qualifications:
            r.qualifications = sorted(set(r.qualifications or []) | set(c.qualifications))
            r.highest_qualification = highest_qualification(r.qualifications)
        if changes:
            db.add(ReviewItem(entity="researcher", entity_id=r.id, reason="verified_field_change", detail=changes))
        r.confidence = max(r.confidence, conf)
        r.last_seen_at = t
        r.last_verified_at = t
        if not historical and r.record_status in ("unverified", "historical"):
            r.record_status = "current"
        cur = next((a for a in r.affiliations if a.institution_id == inst.id and a.is_current), None)
        if cur and c.designation and cur.designation and cur.designation.strip().lower() != c.designation.strip().lower():
            cur.is_current = False
            cur.valid_to = t
            r.affiliations.append(Affiliation(institution_id=inst.id, unit_id=unit.id if unit else cur.unit_id,
                               designation=c.designation, role_category=role, is_pi=is_pi_designation(c.designation),
                               is_current=True, valid_from=t, evidence_id=ev.id, last_seen_at=t))
            db.add(ReviewItem(entity="researcher", entity_id=r.id, reason="designation_change",
                              detail={"old": cur.designation, "new": c.designation, "evidence_url": ev.url}))
        elif cur:
            cur.last_seen_at = t
            if not cur.designation and c.designation:
                cur.designation, cur.role_category = c.designation, role
            if unit and not cur.unit_id:
                cur.unit_id = unit.id
        elif not historical:
            r.affiliations.append(Affiliation(institution_id=inst.id, unit_id=unit.id if unit else None,
                               designation=c.designation, role_category=role, is_pi=is_pi_designation(c.designation),
                               is_current=True, valid_from=t, evidence_id=ev.id, last_seen_at=t))
        status = "updated"
    # PhD scholar module
    if role in ("phd_scholar", "jrf", "srf") or c.is_scholar:
        pr = db.scalar(select(PhdRecord).where(PhdRecord.scholar_id == r.id, PhdRecord.institution_id == inst.id))
        if not pr:
            pr = PhdRecord(scholar_id=r.id, institution_id=inst.id, university_name=inst.name)
            db.add(pr)
        pr.unit_id = unit.id if unit else pr.unit_id
        pr.supervisor_name = c.supervisor_name or pr.supervisor_name
        pr.topic = c.topic or pr.topic
        pr.registration_year = c.registration_year or pr.registration_year
        # current only if listed on a current (non-historical) official page today
        pr.status = "historical" if historical else ("current" if source_type == "official_site" else "unverified")
        pr.evidence_id = ev.id
        pr.last_verified_at = t
        if pr.supervisor_name and not pr.supervisor_id:
            sup = db.scalar(select(Researcher).join(Affiliation, Affiliation.researcher_id == Researcher.id).where(
                Affiliation.institution_id == inst.id, Researcher.name_key == name_key(pr.supervisor_name)))
            if sup:
                pr.supervisor_id = sup.id
    db.flush()
    return r, status, dup_flags


def merge_researchers(db: Session, keep_id: int, drop_id: int, user_id: int | None = None) -> Researcher:
    keep, drop = db.get(Researcher, keep_id), db.get(Researcher, drop_id)
    if not keep or not drop or keep.id == drop.id:
        raise ValueError("invalid merge")
    for a in list(drop.affiliations):
        a.researcher_id = keep.id
    for s in list(drop.specialisations):
        if any(x.node_id == s.node_id for x in keep.specialisations):
            db.delete(s)
        else:
            s.researcher_id = keep.id
    for pr in db.scalars(select(PhdRecord).where(PhdRecord.scholar_id == drop.id)):
        pr.scholar_id = keep.id
    keep.name_variants = sorted(set((keep.name_variants or []) + (drop.name_variants or []) + [drop.full_name]))
    for fld in ("orcid", "official_email", "profile_url", "scholar_url", "research_interests"):
        if not getattr(keep, fld) and getattr(drop, fld):
            setattr(keep, fld, getattr(drop, fld))
    drop.merged_into_id = keep.id
    db.flush()
    db.expire(keep)
    db.expire(drop)
    drop.record_status = "merged"
    lo, hi = sorted((keep_id, drop_id))
    dc = db.scalar(select(DuplicateCandidate).where(DuplicateCandidate.entity == "researcher",
                                                    DuplicateCandidate.a_id == lo, DuplicateCandidate.b_id == hi))
    if dc:
        dc.status, dc.decided_by = "merged", user_id
    db.flush()
    return keep


def institution_duplicates(db: Session, threshold: float = 0.9) -> list[tuple[int, int, float]]:
    insts = db.scalars(select(Institution)).all()
    out = []
    for i, a in enumerate(insts):
        for b in insts[i + 1:]:
            if a.domain and a.domain == b.domain:
                out.append((a.id, b.id, 1.0))
                continue
            s = fuzz.token_sort_ratio(a.name.lower(), b.name.lower()) / 100
            if s >= threshold and a.city == b.city:
                out.append((a.id, b.id, s))
    return out
