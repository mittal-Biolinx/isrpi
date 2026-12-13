"""Biolinx commercial intelligence API (sales/admin only). Writes only bx_ tables."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import (Affiliation, BxLead, BxProductCategory, BxResearchMapping, BxTerritory, ExportLog, Researcher,
                      User)
from ..security import audit, require
from ..services import export as X
from ..services.commercial import build_leads

router = APIRouter(prefix="/api/commercial", tags=["commercial (Biolinx)"])
CRM_STATUSES = {"new", "qualified", "disqualified", "in_crm"}
FOLLOW_UP = {"none", "planned", "contacted", "meeting", "closed"}


@router.get("/mappings")
def mappings(db: Session = Depends(get_db), user: User = Depends(require("commercial"))):
    rows = db.scalars(select(BxResearchMapping).options(selectinload(BxResearchMapping.product_category))).all()
    return [{"id": m.id, "activity": m.activity, "taxonomy_slug": m.taxonomy_slug, "trigger_terms": m.trigger_terms,
             "product_category": m.product_category.name, "application": m.application} for m in rows]


@router.post("/mappings")
def add_mapping(body: dict, db: Session = Depends(get_db), user: User = Depends(require("commercial"))):
    cat = db.scalar(select(BxProductCategory).where(BxProductCategory.name == body.get("product_category")))
    if not cat:
        cat = BxProductCategory(name=body["product_category"])
        db.add(cat)
        db.flush()
    m = BxResearchMapping(activity=body["activity"], taxonomy_slug=body.get("taxonomy_slug", ""),
                          trigger_terms=[t.lower() for t in body.get("trigger_terms", [])], product_category_id=cat.id,
                          application=body.get("application", ""))
    db.add(m)
    audit(db, user, "bx.mapping.add", "bx_mapping", body["activity"])
    db.commit()
    return {"id": m.id}


@router.get("/territories")
def territories(db: Session = Depends(get_db), user: User = Depends(require("commercial"))):
    return [{"id": t.id, "name": t.name, "states": t.states} for t in db.scalars(select(BxTerritory))]


@router.post("/leads/rebuild")
def rebuild(db: Session = Depends(get_db), user: User = Depends(require("commercial"))):
    res = build_leads(db)
    audit(db, user, "bx.leads.rebuild", "bx_lead", "", **res)
    db.commit()
    return res


def _lead_rows(db: Session, level: str, territory_id: int | None, status: str | None, category: str | None):
    stmt = select(BxLead).options(selectinload(BxLead.institution), selectinload(BxLead.territory),
                                  selectinload(BxLead.researcher).selectinload(Researcher.affiliations).selectinload(Affiliation.unit))
    stmt = stmt.where(BxLead.researcher_id.is_(None) if level == "institution" else BxLead.researcher_id.is_not(None))
    if territory_id:
        stmt = stmt.where(BxLead.territory_id == territory_id)
    if status:
        stmt = stmt.where(BxLead.crm_status == status)
    rows = db.scalars(stmt.order_by(BxLead.score.desc())).all()
    if category:
        rows = [l for l in rows if any(x["category"] == category for x in l.relevance)]
    return rows


def _lead(l: BxLead) -> dict:
    r = l.researcher
    cur = next((a for a in r.affiliations if a.is_current), None) if r else None
    return {"id": l.id, "institution_id": l.institution_id, "institution": l.institution.name, "state": l.institution.state,
            "city": l.institution.city, "researcher_id": l.researcher_id, "researcher": r.full_name if r else None,
            "designation": cur.designation if cur else None, "department": cur.unit.name if cur and cur.unit else None,
            "research_area": r.research_interests[:300] if r and r.research_interests else None,
            "official_email": r.official_email if r else None, "official_phone": r.official_phone if r else None, "verification": r.verification if r else None,
            "categories": sorted({x["category"] for x in l.relevance}), "relevance": l.relevance, "score": l.score,
            "territory": l.territory.name if l.territory else None, "crm_status": l.crm_status,
            "assigned_to": l.assigned_to, "follow_up_status": l.follow_up_status, "notes": l.notes,
            "zoho_record_id": l.zoho_record_id}


@router.get("/leads")
def leads(level: str = "researcher", territory_id: int | None = None, status: str | None = None,
          category: str | None = None, page: int = 1, size: int = 50,
          db: Session = Depends(get_db), user: User = Depends(require("commercial"))):
    rows = _lead_rows(db, level, territory_id, status, category)
    return {"total": len(rows), "items": [_lead(l) for l in rows[(page - 1) * size: page * size]],
            "note": "Relevance is an indicator derived from documented research, not proof of purchasing intent."}


@router.patch("/leads/{lid}")
def update_lead(lid: int, body: dict, db: Session = Depends(get_db), user: User = Depends(require("commercial"))):
    l = db.get(BxLead, lid)
    if not l:
        raise HTTPException(404)
    if "crm_status" in body:
        if body["crm_status"] not in CRM_STATUSES:
            raise HTTPException(422, f"crm_status must be one of {sorted(CRM_STATUSES)}")
        l.crm_status = body["crm_status"]
    if "follow_up_status" in body:
        if body["follow_up_status"] not in FOLLOW_UP:
            raise HTTPException(422, f"follow_up_status must be one of {sorted(FOLLOW_UP)}")
        l.follow_up_status = body["follow_up_status"]
    if "assigned_to" in body:
        l.assigned_to = body["assigned_to"]
    if "notes" in body:
        l.notes = body["notes"]
    audit(db, user, "bx.lead.update", "bx_lead", lid, fields=list(body))
    db.commit()
    return _lead(l)


@router.post("/leads/export")
def export_leads(body: dict, db: Session = Depends(get_db), user: User = Depends(require("commercial"))):
    rows = _lead_rows(db, body.get("level", "researcher"), body.get("territory_id"), body.get("status"), body.get("category"))
    rows = [l for l in rows if l.crm_status != "disqualified"][:5000]
    cols = ["Lead ID", "Institution", "City", "State", "Researcher", "Designation", "Department", "Research area",
            "Relevant product categories", "Potential application", "Official email", "Office phone", "Verification", "Territory",
            "CRM status", "Follow-up", "Source evidence"]
    data = []
    for l in rows:
        d = _lead(l)
        data.append([d["id"], d["institution"], d["city"], d["state"], d["researcher"], d["designation"], d["department"],
                     d["research_area"], "; ".join(d["categories"]),
                     "; ".join(sorted({x.get("application", "") for x in l.relevance if x.get("application")})),
                     d["official_email"], d["official_phone"], d["verification"], d["territory"], d["crm_status"], d["follow_up_status"],
                     "; ".join(sorted({x.get("evidence_url") or "" for x in l.relevance if x.get("evidence_url")}))])
    db.add(ExportLog(user_id=user.id, layer="commercial", fmt="xlsx", filters=body, rows=len(data)))
    audit(db, user, "bx.export", "bx_lead", "", rows=len(data))
    db.commit()
    return Response(X.to_xlsx(data, cols, "Biolinx leads"),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="biolinx-leads.xlsx"'})


@router.get("/summary")
def summary(db: Session = Depends(get_db), user: User = Depends(require("commercial"))):
    by_status = dict(db.execute(select(BxLead.crm_status, func.count()).group_by(BxLead.crm_status)).all())
    cats: dict[str, int] = {}
    for l in db.scalars(select(BxLead).where(BxLead.researcher_id.is_not(None))):
        for c in {x["category"] for x in l.relevance}:
            cats[c] = cats.get(c, 0) + 1
    return {"by_status": by_status, "by_category": sorted(cats.items(), key=lambda x: -x[1]),
            "zoho_crm": {"status": "not connected", "plan": "docs/ZOHO_INTEGRATION.md"}}
