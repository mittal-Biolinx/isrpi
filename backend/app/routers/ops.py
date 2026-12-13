"""Crawler management, verification/review, search, export, dashboard."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import serializers as S
from ..config import settings
from ..db import get_db
from ..models import (Affiliation, AuditLog, CorrectionRequest, CrawlPage, CrawlRun, CrawlTarget, DuplicateCandidate,
                      ExportLog, Institution, Job, OrgUnit, PhdRecord, Researcher, ResearcherSpecialisation,
                      ReviewItem, TaxonomyNode, User)
from ..security import audit, require
from ..services import export as X
from ..services.identity import institution_duplicates, merge_researchers
from ..services.search import Query as SQ, parse_nl, search_laboratories, search_researchers
from .directory import R_OPTS

router = APIRouter(prefix="/api", tags=["operations"])


# ------------------------------------------------------------ crawler
class TargetIn(BaseModel):
    institution_id: int
    start_url: str
    seed_urls: list[str] = []
    schedule: str = "monthly"
    max_pages: int = 200
    max_depth: int = 4
    active: bool = True


@router.get("/crawl/targets")
def targets(db: Session = Depends(get_db), user: User = Depends(require("read"))):
    rows = db.scalars(select(CrawlTarget).options(selectinload(CrawlTarget.institution))
                      .join(Institution).order_by(Institution.pilot_rank.is_(None), Institution.pilot_rank)).all()
    return [S.crawl_target(t) for t in rows]


@router.post("/crawl/targets")
def add_target(body: TargetIn, db: Session = Depends(get_db), user: User = Depends(require("crawl"))):
    if not db.get(Institution, body.institution_id):
        raise HTTPException(404, "institution not found")
    if not body.start_url.startswith(("http://", "https://")):
        raise HTTPException(422, "start_url must be http(s)")
    t = CrawlTarget(**body.model_dump())
    db.add(t)
    audit(db, user, "crawl.target.add", "crawl_target", body.start_url)
    db.commit()
    return S.crawl_target(t)


@router.post("/institutions/import")
async def import_institutions(file: UploadFile = File(...), db: Session = Depends(get_db),
                              user: User = Depends(require("crawl"))):
    """Upload a filled-in institution list (.xlsx). Adds researcher pages as crawl starting points; starts nothing."""
    from ..services.institution_import import import_workbook
    data = await file.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(413, "File is larger than 20 MB")
    rep = import_workbook(db, data, file.filename or "")
    if not rep["ok"]:
        raise HTTPException(422, rep["error"])
    audit(db, user, "institutions.import", "file", file.filename or "", **{k: v for k, v in rep.items() if k != "problems"})
    db.commit()
    return rep


def _dept_job_out(j: Job) -> dict:
    p = j.payload or {}
    return {"id": j.id, "status": j.status, "file": p.get("file", ""), "done": p.get("done", 0), "total": p.get("total"),
            "current": p.get("current", ""), "ready": bool(p.get("ready")), "stopped": bool(p.get("stopped")),
            "error": j.error, "created_at": j.created_at.isoformat() if j.created_at else None}


@router.post("/department-finder")
async def start_find_departments(file: UploadFile = File(...), db: Session = Depends(get_db),
                                 user: User = Depends(require("crawl"))):
    """Upload a batch; the worker visits each website and returns it with department pages filled in."""
    from ..services.dept_finder import job_dir
    from openpyxl import load_workbook
    import io as _io
    data = await file.read()
    try:
        load_workbook(_io.BytesIO(data), read_only=True)
    except Exception:
        raise HTTPException(422, "This file could not be opened as an Excel (.xlsx) file.")
    j = Job(kind="find_departments", payload={"file": file.filename or "batch.xlsx", "done": 0})
    db.add(j)
    db.flush()
    (job_dir(j.id) / "input.xlsx").write_bytes(data)
    audit(db, user, "institutions.find_departments", "job", j.id, file=file.filename)
    db.commit()
    return _dept_job_out(j)


@router.get("/department-finder")
def list_find_departments(db: Session = Depends(get_db), user: User = Depends(require("crawl"))):
    jobs = db.scalars(select(Job).where(Job.kind == "find_departments").order_by(Job.id.desc()).limit(20)).all()
    return [_dept_job_out(j) for j in jobs]


@router.post("/department-finder/{jid}/stop")
def stop_find_departments(jid: int, db: Session = Depends(get_db), user: User = Depends(require("crawl"))):
    j = db.get(Job, jid)
    if not j or j.kind != "find_departments":
        raise HTTPException(404, "not found")
    if j.status == "queued":
        j.status = "cancelled"
    j.payload = {**(j.payload or {}), "stop": True}
    db.commit()
    return _dept_job_out(j)


@router.get("/department-finder/{jid}/download")
def download_find_departments(jid: int, db: Session = Depends(get_db), user: User = Depends(require("crawl"))):
    from ..services.dept_finder import job_dir
    j = db.get(Job, jid)
    if not j or j.kind != "find_departments" or not (j.payload or {}).get("ready"):
        raise HTTPException(404, "not ready")
    name = re.sub(r"\.xlsx$", "", (j.payload or {}).get("file", "batch")) + "_with_departments.xlsx"
    return Response((job_dir(jid) / "output.xlsx").read_bytes(),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.patch("/crawl/targets/{tid}")
def edit_target(tid: int, body: dict, db: Session = Depends(get_db), user: User = Depends(require("crawl"))):
    t = db.get(CrawlTarget, tid)
    if not t:
        raise HTTPException(404)
    for k in ("start_url", "seed_urls", "schedule", "max_pages", "max_depth", "active"):
        if k in body:
            setattr(t, k, body[k])
    audit(db, user, "crawl.target.edit", "crawl_target", tid, body=body)
    db.commit()
    return S.crawl_target(t)


@router.post("/crawl/targets/{tid}/run")
def queue_run(tid: int, db: Session = Depends(get_db), user: User = Depends(require("crawl"))):
    t = db.get(CrawlTarget, tid)
    if not t:
        raise HTTPException(404)
    pending = db.scalar(select(CrawlRun).where(CrawlRun.target_id == tid, CrawlRun.status.in_(["queued", "running"])))
    if pending:  # never queue the same website twice
        return {"run_id": pending.id, "status": pending.status, "already": True}
    run = CrawlRun(target_id=tid, status="queued")
    db.add(run)
    db.flush()
    db.add(Job(kind="crawl", payload={"target_id": tid, "run_id": run.id}))
    audit(db, user, "crawl.queue", "crawl_target", tid, run_id=run.id)
    db.commit()
    return {"run_id": run.id, "status": "queued"}


@router.post("/crawl/runs/{rid}/cancel")
def cancel_run(rid: int, db: Session = Depends(get_db), user: User = Depends(require("crawl"))):
    r = db.get(CrawlRun, rid)
    if not r:
        raise HTTPException(404)
    if r.status == "queued":
        r.status, r.finished_at = "cancelled", datetime.now(timezone.utc)
        for j in db.scalars(select(Job).where(Job.kind == "crawl", Job.status == "queued")):
            if (j.payload or {}).get("run_id") == rid:
                j.status = "cancelled"
    elif r.status == "running":
        r.status = "cancel_requested"  # the crawler stops after the current page and keeps what it found
    else:
        raise HTTPException(409, f"run is already {r.status}")
    audit(db, user, "crawl.cancel", "crawl_run", rid)
    db.commit()
    return {"run_id": rid, "status": r.status}


@router.get("/crawl/runs")
def runs(target_id: int | None = None, limit: int = 50, db: Session = Depends(get_db), user: User = Depends(require("read"))):
    stmt = select(CrawlRun).options(selectinload(CrawlRun.target).selectinload(CrawlTarget.institution)).order_by(CrawlRun.id.desc()).limit(limit)
    if target_id:
        stmt = stmt.where(CrawlRun.target_id == target_id)
    return [S.crawl_run(r) for r in db.scalars(stmt)]


@router.get("/crawl/runs/{rid}")
def run_detail(rid: int, db: Session = Depends(get_db), user: User = Depends(require("read"))):
    r = db.get(CrawlRun, rid)
    if not r:
        raise HTTPException(404)
    pages = db.scalars(select(CrawlPage).where(CrawlPage.target_id == r.target_id).order_by(CrawlPage.page_score.desc()).limit(300)).all()
    return {**S.crawl_run(r, full=True), "pages": [
        {"url": p.url, "type": p.page_type, "score": p.page_score, "status": p.http_status, "error": p.error,
         "title": p.title, "fetched_at": p.fetched_at.isoformat() if p.fetched_at else None, "gone": p.gone} for p in pages]}


# ------------------------------------------------------------ verification & review
@router.get("/review")
def review_queue(status: str = "open", reason: str | None = None, page: int = 1, size: int = 50,
                 db: Session = Depends(get_db), user: User = Depends(require("read"))):
    stmt = select(ReviewItem).where(ReviewItem.status == status)
    if reason:
        stmt = stmt.where(ReviewItem.reason == reason)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(ReviewItem.id.desc()).offset((page - 1) * size).limit(size)).all()
    names = dict(db.execute(select(Researcher.id, Researcher.full_name).where(Researcher.id.in_([x.entity_id for x in rows]))).all())
    return {"total": total, "items": [{"id": x.id, "entity": x.entity, "entity_id": x.entity_id, "name": names.get(x.entity_id),
                                       "reason": x.reason, "detail": x.detail, "status": x.status, "note": x.note,
                                       "created_at": x.created_at.isoformat()} for x in rows]}


class ResolveIn(BaseModel):
    action: str  # resolve|dismiss|mark_historical|verify
    note: str = ""


@router.post("/review/{item_id}")
def resolve(item_id: int, body: ResolveIn, db: Session = Depends(get_db), user: User = Depends(require("curate"))):
    it = db.get(ReviewItem, item_id)
    if not it:
        raise HTTPException(404)
    if it.entity == "researcher":
        r = db.get(Researcher, it.entity_id)
        if r and body.action == "mark_historical":
            r.record_status, r.verification = "historical", "C"
            for a in r.affiliations:
                if a.is_current:
                    a.is_current, a.valid_to = False, datetime.now(timezone.utc)
        elif r and body.action == "verify":
            r.verification, r.last_verified_at = "A", datetime.now(timezone.utc)
    it.status = "dismissed" if body.action == "dismiss" else "resolved"
    it.resolved_by, it.note = user.id, body.note
    audit(db, user, f"review.{body.action}", it.entity, it.entity_id, item=item_id, note=body.note)
    db.commit()
    return {"ok": True}


@router.get("/duplicates")
def duplicates(status: str = "pending", db: Session = Depends(get_db), user: User = Depends(require("read"))):
    rows = db.scalars(select(DuplicateCandidate).where(DuplicateCandidate.status == status, DuplicateCandidate.entity == "researcher")
                      .order_by(DuplicateCandidate.score.desc()).limit(200)).all()
    ids = {i for d in rows for i in (d.a_id, d.b_id)}
    rs = {r.id: r for r in db.scalars(select(Researcher).where(Researcher.id.in_(ids)).options(*R_OPTS)).unique()}
    return [{"id": d.id, "score": d.score, "reasons": d.reasons, "status": d.status,
             "a": S.researcher_brief(rs[d.a_id]) if d.a_id in rs else None,
             "b": S.researcher_brief(rs[d.b_id]) if d.b_id in rs else None} for d in rows]


class DupDecision(BaseModel):
    decision: str  # merge|distinct
    keep_id: int | None = None


@router.post("/duplicates/{did}")
def decide_duplicate(did: int, body: DupDecision, db: Session = Depends(get_db), user: User = Depends(require("curate"))):
    d = db.get(DuplicateCandidate, did)
    if not d or d.status != "pending":
        raise HTTPException(404)
    if body.decision == "merge":
        keep = body.keep_id or d.a_id
        drop = d.b_id if keep == d.a_id else d.a_id
        merge_researchers(db, keep, drop, user.id)
    else:
        d.status, d.decided_by = "distinct", user.id
    audit(db, user, f"duplicate.{body.decision}", "researcher", f"{d.a_id},{d.b_id}")
    db.commit()
    return {"ok": True}


@router.get("/duplicates/institutions")
def inst_dups(db: Session = Depends(get_db), user: User = Depends(require("read"))):
    return [{"a": a, "b": b, "score": s} for a, b, s in institution_duplicates(db)]


@router.get("/corrections")
def corrections(db: Session = Depends(get_db), user: User = Depends(require("curate"))):
    return [{"id": c.id, "researcher_id": c.researcher_id, "kind": c.kind, "requester_name": c.requester_name,
             "requester_email": c.requester_email, "message": c.message, "status": c.status, "resolution": c.resolution,
             "created_at": c.created_at.isoformat()} for c in db.scalars(select(CorrectionRequest).order_by(CorrectionRequest.id.desc()))]


@router.post("/corrections/{cid}")
def handle_correction(cid: int, body: dict, db: Session = Depends(get_db), user: User = Depends(require("curate"))):
    c = db.get(CorrectionRequest, cid)
    if not c:
        raise HTTPException(404)
    c.status, c.resolution = body.get("status", "resolved"), body.get("resolution", "")
    if c.kind == "removal" and c.status == "resolved" and c.researcher_id:
        r = db.get(Researcher, c.researcher_id)
        if r:
            r.suppressed = True  # hidden everywhere; retained only as a suppression marker
            r.official_email = None
            r.photo_url = None
    audit(db, user, "correction.handle", "correction", cid, status=c.status)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------ search
class SearchIn(BaseModel):
    q: str = ""
    topic: str | None = None
    states: list[str] = []
    city: str | None = None
    agency: str | None = None
    institution_id: int | None = None
    unit: str | None = None
    roles: list[str] = []
    pi_only: bool = False
    supervisors_only: bool = False
    node_id: int | None = None
    qualification: str | None = None
    verification: str | None = None
    include_historical: bool = False
    page: int = 1
    size: int = 25


def _to_query(body: SearchIn) -> SQ:
    q = parse_nl(body.q) if body.q else SQ()
    for k in ("topic", "city", "agency", "institution_id", "unit", "node_id", "qualification", "verification"):
        v = getattr(body, k)
        if v:
            setattr(q, k, v)
    if body.states:
        q.states = body.states
    if body.roles:
        q.roles = body.roles
    q.pi_only = q.pi_only or body.pi_only
    q.supervisors_only = q.supervisors_only or body.supervisors_only
    q.include_historical = body.include_historical
    return q


@router.post("/search")
def search(body: SearchIn, db: Session = Depends(get_db), user: User = Depends(require("read"))):
    q = _to_query(body)
    interp = {"topic": q.topic, "states": q.states, "agency": q.agency, "roles": q.roles, "pi_only": q.pi_only,
              "supervisors_only": q.supervisors_only, "entity": q.entity}
    if q.entity == "laboratories":
        labs, meta = search_laboratories(db, q)
        return {"entity": "laboratories", "interpretation": {**interp, "expanded_terms": meta["terms"]}, "total": len(labs), "items": labs}
    total, hits, meta = search_researchers(db, q, body.page, min(body.size, 100))
    return {"entity": "researchers", "interpretation": {**interp, "expanded_terms": meta["terms"]}, "total": total,
            "items": [S.researcher_brief(r, why) for _, r, why in hits]}


# ------------------------------------------------------------ export
@router.post("/export/{fmt}")
def export(fmt: str, body: SearchIn, db: Session = Depends(get_db), user: User = Depends(require("export"))):
    if fmt not in ("xlsx", "csv"):
        raise HTTPException(400, "fmt must be xlsx or csv")
    q = _to_query(body)
    total, hits, _ = search_researchers(db, q, 1, settings.export_row_limit, cap=settings.export_row_limit)
    rows = [X.researcher_row(r) for _, r, _ in hits]
    db.add(ExportLog(user_id=user.id, fmt=fmt, filters=body.model_dump(), rows=len(rows)))
    audit(db, user, "export", "researchers", "", fmt=fmt, rows=len(rows), total=total)
    db.commit()
    data = X.to_xlsx(rows) if fmt == "xlsx" else X.to_csv(rows)
    mt = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if fmt == "xlsx" else "text/csv"
    return Response(data, media_type=mt, headers={
        "Content-Disposition": f'attachment; filename="isrip-researchers.{fmt}"',
        "X-Total-Matches": str(total), "X-Rows-Exported": str(len(rows))})


# ------------------------------------------------------------ dashboard
@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(require("read"))):
    live = (Researcher.merged_into_id.is_(None), Researcher.suppressed.is_(False))
    cur = select(Affiliation.researcher_id).where(Affiliation.is_current.is_(True))

    def role_count(roles):
        return db.scalar(select(func.count(func.distinct(Affiliation.researcher_id))).join(Researcher).where(
            Affiliation.is_current.is_(True), Affiliation.role_category.in_(roles), *live))
    by_state = db.execute(select(Institution.state, func.count(func.distinct(Affiliation.researcher_id)))
                          .join(Affiliation, Affiliation.institution_id == Institution.id).join(Researcher)
                          .where(Affiliation.is_current.is_(True), *live).group_by(Institution.state)
                          .order_by(func.count(func.distinct(Affiliation.researcher_id)).desc())).all()
    by_agency = db.execute(select(Institution.agency, func.count(func.distinct(Affiliation.researcher_id)))
                           .join(Affiliation, Affiliation.institution_id == Institution.id).join(Researcher)
                           .where(Affiliation.is_current.is_(True), *live).group_by(Institution.agency)
                           .order_by(func.count(func.distinct(Affiliation.researcher_id)).desc())).all()
    by_disc = db.execute(select(TaxonomyNode.name, func.count(func.distinct(ResearcherSpecialisation.researcher_id)))
                         .join(ResearcherSpecialisation).where(TaxonomyNode.parent_id.is_(None))
                         .group_by(TaxonomyNode.name).order_by(func.count(func.distinct(ResearcherSpecialisation.researcher_id)).desc())).all()
    runs = db.scalars(select(CrawlRun).where(CrawlRun.status.in_(["done", "failed"]))).all()
    pages_ok = sum(r.pages_fetched + r.pages_unchanged for r in runs)
    pages_all = pages_ok + sum(r.pages_failed + r.pages_blocked for r in runs)
    recent = db.scalars(select(Researcher).where(*live).options(*R_OPTS).order_by(Researcher.updated_at.desc()).limit(10)).unique().all()
    return {
        "researchers_total": db.scalar(select(func.count()).select_from(Researcher).where(*live)),
        "researchers_current": db.scalar(select(func.count()).select_from(Researcher).where(*live, Researcher.record_status == "current")),
        "researchers_verified_A": db.scalar(select(func.count()).select_from(Researcher).where(*live, Researcher.verification == "A")),
        "researchers_B": db.scalar(select(func.count()).select_from(Researcher).where(*live, Researcher.verification == "B")),
        "researchers_C": db.scalar(select(func.count()).select_from(Researcher).where(*live, Researcher.verification == "C")),
        "demo_records": db.scalar(select(func.count()).select_from(Researcher).where(Researcher.is_demo.is_(True))),
        "institutions": db.scalar(select(func.count()).select_from(Institution).where(Institution.category != "Agency / ministry")),
        "institutions_crawled": db.scalar(select(func.count()).select_from(Institution).where(Institution.last_crawled_at.is_not(None))),
        "departments": db.scalar(select(func.count()).select_from(OrgUnit).where(OrgUnit.kind.in_(["department", "centre"]))),
        "laboratories": db.scalar(select(func.count()).select_from(OrgUnit).where(OrgUnit.kind.in_(["laboratory", "group"]))),
        "phd_scholars": db.scalar(select(func.count(func.distinct(PhdRecord.scholar_id)))),
        "phd_current": db.scalar(select(func.count(func.distinct(PhdRecord.scholar_id))).where(PhdRecord.status == "current")),
        "scientists": role_count(["permanent_scientist", "principal_scientist", "project_scientist", "research_officer"]),
        "faculty": role_count(["professor", "associate_professor", "assistant_professor"]),
        "principal_investigators": db.scalar(select(func.count(func.distinct(Affiliation.researcher_id))).join(Researcher).where(
            Affiliation.is_current.is_(True), *live, (Affiliation.is_pi.is_(True)) | Affiliation.role_category.in_(["principal_investigator", "lab_head"]))),
        "awaiting_review": db.scalar(select(func.count()).select_from(ReviewItem).where(ReviewItem.status == "open")),
        "duplicates_pending": db.scalar(select(func.count()).select_from(DuplicateCandidate).where(DuplicateCandidate.status == "pending")),
        "crawl_runs": len(runs),
        "crawler_success_rate": round(pages_ok / pages_all, 3) if pages_all else None,
        "by_state": [{"state": s or "Unknown", "count": c} for s, c in by_state],
        "by_agency": [{"agency": a or "Unknown", "count": c} for a, c in by_agency],
        "by_discipline": [{"discipline": d, "count": c} for d, c in by_disc],
        "recent": [S.researcher_brief(r) for r in recent],
    }


@router.get("/reports/updates")
def update_report(days: int = 30, db: Session = Depends(get_db), user: User = Depends(require("read"))):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rs = db.scalars(select(CrawlRun).where(CrawlRun.finished_at >= since).options(
        selectinload(CrawlRun.target).selectinload(CrawlTarget.institution))).all()
    return {"since": since.isoformat(), "runs": [S.crawl_run(r, full=True) for r in rs],
            "new_researchers": sum(r.researchers_created for r in rs),
            "updated_researchers": sum(r.researchers_updated for r in rs),
            "review_items": db.scalar(select(func.count()).select_from(ReviewItem).where(ReviewItem.created_at >= since))}


@router.get("/audit")
def audit_log(limit: int = 200, db: Session = Depends(get_db), user: User = Depends(require("admin"))):
    return [{"id": a.id, "at": a.at.isoformat(), "user_id": a.user_id, "action": a.action, "entity": a.entity,
             "entity_id": a.entity_id, "detail": a.detail} for a in db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit))]


@router.get("/exports")
def export_log(db: Session = Depends(get_db), user: User = Depends(require("admin"))):
    return [{"id": e.id, "at": e.at.isoformat(), "user_id": e.user_id, "layer": e.layer, "fmt": e.fmt, "rows": e.rows,
             "filters": e.filters} for e in db.scalars(select(ExportLog).order_by(ExportLog.id.desc()).limit(200))]
