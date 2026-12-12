"""Biolinx commercial intelligence: maps documented research activity to product relevance.

Reads the directory layer, writes only bx_ tables. Relevance is an indicator,
never proof of purchasing intent. Only evidence from sources whose licence
allows commercial use is considered (see DataSource.commercial_use_allowed).
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..models import (Affiliation, BxLead, BxResearchMapping, BxTerritory, DataSource, Researcher,
                      ResearcherSpecialisation)


def build_leads(db: Session) -> dict:
    allowed = {d.key for d in db.scalars(select(DataSource).where(DataSource.commercial_use_allowed.is_(True)))}
    mappings = db.scalars(select(BxResearchMapping).options(selectinload(BxResearchMapping.product_category))).all()
    territories = db.scalars(select(BxTerritory)).all()
    state_to_terr = {s: t.id for t in territories for s in t.states}
    researchers = db.scalars(select(Researcher).where(
        Researcher.merged_into_id.is_(None), Researcher.suppressed.is_(False), Researcher.record_status == "current")
        .options(selectinload(Researcher.specialisations).selectinload(ResearcherSpecialisation.node),
                 selectinload(Researcher.affiliations).selectinload(Affiliation.institution),
                 selectinload(Researcher.primary_evidence))).all()
    created = updated = skipped_license = 0
    inst_rollup: dict[int, dict] = {}
    for r in researchers:
        ev = r.primary_evidence
        if ev and ev.data_source_key not in allowed:
            skipped_license += 1
            continue
        cur = next((a for a in r.affiliations if a.is_current), None)
        if not cur:
            continue
        text = (r.research_interests or "").lower()
        slugs = {s.node.slug for s in r.specialisations}
        rel = []
        for m in mappings:
            terms = [t for t in m.trigger_terms if t in text]
            if (m.taxonomy_slug and m.taxonomy_slug in slugs) or terms:
                rel.append({"category": m.product_category.name, "activity": m.activity, "application": m.application,
                            "matched_terms": terms, "via_specialisation": m.taxonomy_slug in slugs,
                            "evidence_url": ev.url if ev else r.profile_url})
        if not rel:
            continue
        lead = db.scalar(select(BxLead).where(BxLead.institution_id == cur.institution_id, BxLead.researcher_id == r.id))
        if not lead:
            lead = BxLead(institution_id=cur.institution_id, researcher_id=r.id)
            db.add(lead)
            created += 1
        else:
            updated += 1
        lead.relevance = rel
        lead.score = round(len({x["category"] for x in rel}) + r.confidence, 2)
        lead.territory_id = state_to_terr.get(cur.institution.state)
        roll = inst_rollup.setdefault(cur.institution_id, {"cats": set(), "n": 0, "state": cur.institution.state})
        roll["cats"].update(x["category"] for x in rel)
        roll["n"] += 1
    for iid, roll in inst_rollup.items():
        lead = db.scalar(select(BxLead).where(BxLead.institution_id == iid, BxLead.researcher_id.is_(None)))
        if not lead:
            lead = BxLead(institution_id=iid, researcher_id=None)
            db.add(lead)
            created += 1
        lead.relevance = [{"category": c, "activity": "institution roll-up", "researchers": roll["n"]} for c in sorted(roll["cats"])]
        lead.score = round(len(roll["cats"]) + roll["n"] / 10, 2)
        lead.territory_id = state_to_terr.get(roll["state"])
    db.commit()
    return {"created": created, "updated": updated, "skipped_license": skipped_license}
