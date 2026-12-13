"""Crawl orchestration: discovery -> fetch -> classify -> extract -> ingest -> change report."""
from __future__ import annotations

import gzip
import heapq
import logging
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...config import settings
from ...models import (Affiliation, CrawlPage, CrawlRun, CrawlTarget, Evidence, Institution, ReviewItem)
from ..text import clean_name, is_non_research
from ..classify import classify_researcher, load_matchers
from ..extraction.heuristic import extract_people, looks_like_name
from ..extraction.llm import extract_with_llm
from ..extraction.pdf import pdf_to_pseudo_html, pdf_to_text
from ..identity import ingest_candidate
from .discovery import NOT_PEOPLE_RE, classify_page, extract_links, parse_sitemap, registrable
from .fetcher import Fetcher

log = logging.getLogger(__name__)
EXTRACT_TYPES = {"directory", "profile", "phd_list", "historical"}
# Bump when extraction rules change so unchanged pages are read again with the new rules.
EXTRACTOR_VERSION = 5

SCHEDULE_DAYS = {"daily": 1, "weekly": 7, "monthly": 30}


def now():
    return datetime.now(timezone.utc)


def _snapshot(target_id: int, h: str, body: bytes) -> str:
    d = os.path.join(settings.snapshot_dir, str(target_id))
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"{h}.gz")
    if not os.path.exists(p):
        with gzip.open(p, "wb") as f:
            f.write(body)
    return p


def _load_snapshot(path: str) -> bytes | None:
    try:
        with gzip.open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def ensure_domain(inst: Institution):
    if inst.website and not inst.domain:
        inst.domain = registrable(urlsplit(inst.website).netloc)


def run_crawl(db: Session, target_id: int, fetcher: Fetcher | None = None, llm_client=None,
              run: CrawlRun | None = None) -> CrawlRun:
    target = db.get(CrawlTarget, target_id)
    inst = target.institution
    ensure_domain(inst)
    own_fetcher = fetcher is None
    fetcher = fetcher or Fetcher()
    run = run or CrawlRun(target_id=target.id)
    run.status, run.started_at = "running", now()
    db.add(run)
    db.commit()
    started = run.started_at
    matchers = load_matchers(db)
    report = {"new_researchers": [], "designation_changes": 0, "blocked": [], "broken": [], "failed": [],
              "not_seen": [], "page_types": {}, "new_units": 0, "extraction": {"heuristic": 0, "llm": 0}}
    frontier: list[tuple[float, int, int, str]] = []
    counter = 0

    def push(url: str, score: float, depth: int):
        nonlocal counter
        counter += 1
        heapq.heappush(frontier, (-score, depth, counter, url))

    push(target.start_url, 10, 0)
    seeds = list(target.seed_urls or [])
    for s in seeds:
        push(s, 20, 1)
    # department pages given by a person: people found there (and on profiles linked from there) get that department
    dept_of: dict[str, str] = {u: d for u, d in (target.seed_labels or {}).items() if d}
    # many department pages need more room than one list page: about 80 pages per department, at most 3000
    budget = min(3000, max(target.max_pages, 80 * len(seeds)))
    # sitemaps (robots-declared + /sitemap.xml)
    try:
        sm_urls = fetcher.sitemaps(target.start_url) or []
        origin = f"{urlsplit(target.start_url).scheme}://{urlsplit(target.start_url).netloc}"
        sm_urls = sm_urls or [origin + "/sitemap.xml"]
        from .discovery import score_link
        for sm in sm_urls[:5]:
            res = fetcher.fetch(sm)
            if not res.ok:
                continue
            pages, children = parse_sitemap(res.body)
            for ch in children[:10]:
                r2 = fetcher.fetch(ch)
                if r2.ok:
                    pages += parse_sitemap(r2.body)[0]
            for u in pages[:5000]:
                sc = score_link("", u)
                if sc > 1:
                    push(u, sc, 1)
    except Exception as e:  # sitemap problems never abort a crawl
        log.info("sitemap discovery failed: %s", e)

    visited: set[str] = set()
    # Count people, not sightings: one person on a list page and a profile page is one researcher.
    created_ids: set[int] = set()
    updated_ids: set[int] = set()
    units_before = len(inst.units)
    try:
        while frontier and run.pages_fetched + run.pages_unchanged < budget:
            # a person can cancel a running crawl from the Crawler screen; stop at the next page
            if db.scalar(select(CrawlRun.status).where(CrawlRun.id == run.id)) == "cancel_requested":
                report["cancelled"] = True
                break
            negscore, depth, _, url = heapq.heappop(frontier)
            if url in visited:
                continue
            visited.add(url)
            page = db.scalar(select(CrawlPage).where(CrawlPage.target_id == target.id, CrawlPage.url == url))
            if page is None:
                page = CrawlPage(target_id=target.id, url=url)
                db.add(page)
                db.flush()
            res = fetcher.fetch(url, etag=page.etag, last_modified=page.last_modified)
            page.fetched_at = now()
            page.http_status = res.status
            page.robots_allowed = res.robots_allowed
            if res.blocked_reason:
                page.error = res.blocked_reason
                run.pages_blocked += 1
                report["blocked"].append({"url": url, "reason": res.blocked_reason})
                db.commit()
                continue
            if res.error or (res.status and res.status >= 400):
                page.error = res.error or f"HTTP {res.status}"
                if res.status in (404, 410):
                    page.gone = True
                    report["broken"].append(url)
                else:
                    report["failed"].append({"url": url, "error": page.error})
                run.pages_failed += 1
                db.commit()
                continue
            unchanged = res.not_modified or (page.content_hash and page.content_hash == res.content_hash)
            body = res.body
            if unchanged:
                run.pages_unchanged += 1
                body = _load_snapshot(page.snapshot_path) or b""
                # people evidenced on an unchanged page are still listed there
                for a in db.scalars(select(Affiliation).join(Evidence, Affiliation.evidence_id == Evidence.id)
                                    .where(Evidence.page_id == page.id, Affiliation.is_current.is_(True))):
                    a.last_seen_at = now()
                    a.researcher.last_seen_at = now()
            else:
                run.pages_fetched += 1
                page.content_hash, page.etag, page.last_modified = res.content_hash, res.etag, res.last_modified
                page.content_type = res.content_type
                page.gone = False
                page.error = ""
                if body:
                    page.snapshot_path = _snapshot(target.id, res.content_hash, body)
            is_pdf = page.content_type == "application/pdf" or url.lower().endswith(".pdf")
            if is_pdf:
                html = pdf_to_pseudo_html(pdf_to_text(body)) if body else ""
            else:
                html = body.decode("utf-8", errors="replace") if body else (res.text or "")
            if not html:
                db.commit()
                continue
            pc = classify_page(html, url)
            ptype = "pdf_" + pc.page_type if is_pdf else pc.page_type
            page.page_type, page.page_score = ptype, pc.score
            page.title = (pc.signals.get("title") or "")[:500]
            report["page_types"][ptype] = report["page_types"].get(ptype, 0) + 1

            stale = page.extractor_version != EXTRACTOR_VERSION
            not_people = bool(NOT_PEOPLE_RE.search(urlsplit(url).path + "?" + (urlsplit(url).query or "") + " " + (pc.signals.get("title") or "")))
            if not_people and len(report.setdefault("skipped_not_people", [])) < 50:
                report["skipped_not_people"].append(url)
            if (not unchanged or stale) and not not_people and (pc.page_type in EXTRACT_TYPES or (is_pdf and pc.page_type != "other")):
                page.extractor_version = EXTRACTOR_VERSION
                before_ids = {a.researcher_id for a in db.scalars(
                    select(Affiliation).join(Evidence, Affiliation.evidence_id == Evidence.id).where(Evidence.page_id == page.id))}
                cands, method = None, "heuristic"
                llm = extract_with_llm(html, url, client=llm_client) if (settings.llm_enabled or llm_client) else None
                if llm is not None:
                    cands, method = llm[1], "llm"
                if not cands:
                    cands, method = extract_people(html, url, pc.page_type if pc.page_type != "historical" else "directory"), "heuristic"
                skipped = [c for c in cands if is_non_research(c.designation)]
                cands = [c for c in cands if not is_non_research(c.designation)]
                report["non_research_skipped"] = report.get("non_research_skipped", 0) + len(skipped)
                report["extraction"][method] += len(cands)
                seen_now = set()
                for c in cands:
                    if not c.department and dept_of.get(url):
                        c.department = dept_of[url]
                    ev = Evidence(url=url, source_type="pdf" if is_pdf else "official_site", content_hash=res.content_hash,
                                  snippet=c.snippet, extraction_method=method, page_id=page.id)
                    db.add(ev)
                    db.flush()
                    r, status, dups = ingest_candidate(db, inst, c, ev, "pdf" if is_pdf else "official_site",
                                                       historical=pc.page_type == "historical")
                    seen_now.add(r.id)
                    run.profiles_found += 1
                    run.duplicates_flagged += dups
                    if status == "created":
                        created_ids.add(r.id)
                        if len(report["new_researchers"]) < 200:
                            report["new_researchers"].append({"id": r.id, "name": r.full_name, "url": url})
                    elif r.id not in created_ids:
                        updated_ids.add(r.id)  # existed before this run
                    run.researchers_created, run.researchers_updated = len(created_ids), len(updated_ids)
                    classify_researcher(db, r, matchers, evidence_id=ev.id)
                for rid in before_ids - seen_now:
                    db.add(ReviewItem(entity="researcher", entity_id=rid, reason="not_seen_on_source",
                                      detail={"url": url, "run_id": run.id}))
                    report["not_seen"].append(rid)
            # discovery
            if not is_pdf and depth < target.max_depth:
                for ln in extract_links(html, url, target.start_url):
                    if ln.url in visited:
                        continue
                    sc = ln.score
                    if pc.page_type in ("directory", "phd_list", "historical") and looks_like_name(clean_name(ln.anchor)[0]):
                        sc += 12  # profile pages linked from a directory: usually where e-mail and phone are
                        if dept_of.get(url):
                            dept_of.setdefault(ln.url, dept_of[url])
                    if depth == 0 and sc >= 0:
                        sc += 0.5
                    if sc > 0.9:
                        push(ln.url, sc - depth * 0.3, depth + 1)
            db.commit()
        run.status = "cancelled" if report.get("cancelled") else "done"
    except Exception as e:  # record failure, keep partial results
        log.exception("crawl failed")
        db.rollback()
        run = db.get(CrawlRun, run.id)
        run.status, run.error = "failed", f"{type(e).__name__}: {e}"
    finally:
        if own_fetcher:
            fetcher.close()
    inst = db.get(Institution, inst.id)
    report["new_units"] = max(0, len(inst.units) - units_before)
    report["designation_changes"] = len(db.scalars(select(ReviewItem).where(
        ReviewItem.reason == "designation_change", ReviewItem.created_at >= started)).all())
    report["budget_exhausted"] = bool(frontier)
    run.report = report
    run.finished_at = now()
    target = db.get(CrawlTarget, target_id)
    target.last_run_at = run.finished_at
    days = SCHEDULE_DAYS.get(target.schedule)
    target.next_run_at = run.finished_at + timedelta(days=days) if days else None
    inst.last_crawled_at = run.finished_at
    db.commit()
    return run
