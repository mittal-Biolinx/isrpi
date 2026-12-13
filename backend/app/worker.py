"""Background worker: runs queued jobs and schedules due crawls.

Run: ``python -m app.worker`` (loops) or ``python -m app.worker --once``.
Uses the DB as the queue so the MVP needs no broker; swap for Celery+Redis
when running several workers (see docs/blueprint/07-crawler.md).
"""
from __future__ import annotations

import argparse
import logging
import time
from datetime import datetime, timezone

from sqlalchemy import select

from .db import SessionLocal, init_db
from .models import CrawlRun, CrawlTarget, Job
from .services.commercial import build_leads
from .services.crawler.engine import run_crawl

log = logging.getLogger("isrip.worker")


def now():
    return datetime.now(timezone.utc)


def schedule_due(db) -> int:
    n = 0
    for t in db.scalars(select(CrawlTarget).where(CrawlTarget.active.is_(True), CrawlTarget.schedule != "manual")):
        # A website is never crawled until a person starts its first run; after that the schedule applies.
        due = t.last_run_at is not None and t.next_run_at is not None and \
            t.next_run_at.replace(tzinfo=t.next_run_at.tzinfo or timezone.utc) <= now()
        pending = db.scalar(select(CrawlRun).where(CrawlRun.target_id == t.id, CrawlRun.status.in_(["queued", "running"])))
        if due and not pending:
            run = CrawlRun(target_id=t.id, status="queued")
            db.add(run)
            db.flush()
            db.add(Job(kind="crawl", payload={"target_id": t.id, "run_id": run.id}))
            n += 1
    db.commit()
    return n


def run_one(db) -> bool:
    job = db.scalar(select(Job).where(Job.status == "queued").order_by(Job.id).limit(1))
    if not job:
        return False
    if job.kind == "crawl" and job.payload.get("run_id"):
        r = db.get(CrawlRun, job.payload["run_id"])
        if r and r.status in ("cancelled", "cancel_requested"):
            r.status = "cancelled"
            job.status, job.finished_at = "cancelled", now()
            db.commit()
            return True
    job.status, job.started_at, job.attempts = "running", now(), job.attempts + 1
    db.commit()
    try:
        if job.kind == "crawl":
            run = db.get(CrawlRun, job.payload.get("run_id")) if job.payload.get("run_id") else None
            run_crawl(db, job.payload["target_id"], run=run)
        elif job.kind == "build_leads":
            build_leads(db)
        elif job.kind == "find_departments":
            from .services.dept_finder import run_job
            run_job(db, job.id)
        job = db.get(Job, job.id)
        job.status = "done"
    except Exception as e:  # pragma: no cover
        log.exception("job %s failed", job.id)
        db.rollback()
        job = db.get(Job, job.id)
        job.status, job.error = "failed", str(e)
    job.finished_at = now()
    db.commit()
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--no-schedule", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    init_db()
    while True:
        with SessionLocal() as db:
            if not args.no_schedule:
                schedule_due(db)
            worked = run_one(db)
        if args.once and not worked:
            break
        if not worked:
            time.sleep(10)


if __name__ == "__main__":
    main()
