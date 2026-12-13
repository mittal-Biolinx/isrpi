"""Plain-dict serializers for API responses."""
from __future__ import annotations

from .models import (Affiliation, CrawlRun, CrawlTarget, Institution, PhdRecord, Researcher)


def _d(dt):
    return dt.isoformat() if dt else None


def institution(i: Institution, counts: dict | None = None) -> dict:
    return {"id": i.id, "name": i.name, "short_name": i.short_name, "parent_id": i.parent_id, "category": i.category,
            "agency": i.agency, "ministry": i.ministry, "website": i.website, "domain": i.domain, "city": i.city,
            "state": i.state, "pincode": i.pincode, "disciplines": i.disciplines, "directory_url": i.directory_url,
            "source_url": i.source_url, "is_pilot": i.is_pilot, "pilot_rank": i.pilot_rank, "access_note": i.access_note,
            "last_crawled_at": _d(i.last_crawled_at), "is_demo": i.is_demo, **(counts or {})}


def affiliation(a: Affiliation) -> dict:
    return {"id": a.id, "institution_id": a.institution_id, "institution": a.institution.name if a.institution else None,
            "institution_state": a.institution.state if a.institution else None,
            "unit": a.unit.name if a.unit else None, "unit_kind": a.unit.kind if a.unit else None,
            "designation": a.designation, "role_category": a.role_category, "is_pi": a.is_pi,
            "is_current": a.is_current, "valid_from": _d(a.valid_from), "valid_to": _d(a.valid_to),
            "last_seen_at": _d(a.last_seen_at),
            "evidence": {"url": a.evidence.url, "snippet": a.evidence.snippet, "method": a.evidence.extraction_method,
                         "collected_at": _d(a.evidence.collected_at), "source_type": a.evidence.source_type} if a.evidence else None}


def researcher_brief(r: Researcher, why: list[str] | None = None) -> dict:
    cur = next((a for a in r.affiliations if a.is_current), r.affiliations[0] if r.affiliations else None)
    return {"id": r.id, "full_name": r.full_name, "honorific": r.honorific,
            "designation": cur.designation if cur else None, "role_category": cur.role_category if cur else None,
            "institution": cur.institution.name if cur else None, "institution_id": cur.institution_id if cur else None,
            "unit": cur.unit.name if cur and cur.unit else None,
            "state": cur.institution.state if cur else None, "city": cur.institution.city if cur else None,
            "specialisations": sorted({s.node.name for s in r.specialisations}),
            "verification": r.verification, "record_status": r.record_status, "confidence": r.confidence,
            "last_verified_at": _d(r.last_verified_at), "is_demo": r.is_demo,
            "official_email": r.official_email, "official_phone": r.official_phone,
            "source_url": r.primary_evidence.url if r.primary_evidence else None, "why": why or []}


def researcher_full(r: Researcher, phd: list[PhdRecord], supervised: list[PhdRecord]) -> dict:
    return {**researcher_brief(r), "name_variants": r.name_variants, "qualifications": r.qualifications,
            "highest_qualification": r.highest_qualification, "phd_status": r.phd_status,
            "research_interests": r.research_interests, "keywords": r.keywords, "orcid": r.orcid,
            "scholar_url": r.scholar_url, "profile_url": r.profile_url,
            "employment_status": r.employment_status, "first_seen_at": _d(r.first_seen_at),
            "last_seen_at": _d(r.last_seen_at),
            "affiliations": [affiliation(a) for a in sorted(r.affiliations, key=lambda a: (not a.is_current, a.id))],
            "specialisation_detail": [{"name": s.node.name, "score": s.score, "terms": s.matched_terms,
                                       "reasoning": s.reasoning, "method": s.method} for s in
                                      sorted(r.specialisations, key=lambda s: -s.score)],
            "phd": [phd_record(p) for p in phd], "supervises": [phd_record(p) for p in supervised]}


def phd_record(p: PhdRecord) -> dict:
    return {"id": p.id, "scholar_id": p.scholar_id, "scholar": p.scholar.full_name if p.scholar else None,
            "institution_id": p.institution_id, "institution": p.institution.name if p.institution else None,
            "university_name": p.university_name, "lab_name": p.lab_name, "supervisor_id": p.supervisor_id,
            "supervisor_name": p.supervisor_name, "co_supervisor_name": p.co_supervisor_name, "topic": p.topic,
            "thesis_title": p.thesis_title, "registration_year": p.registration_year,
            "expected_completion_year": p.expected_completion_year, "status": p.status,
            "source_url": p.evidence.url if p.evidence else None, "last_verified_at": _d(p.last_verified_at)}


def crawl_target(t: CrawlTarget) -> dict:
    return {"id": t.id, "institution_id": t.institution_id, "institution": t.institution.name, "start_url": t.start_url,
            "seed_urls": t.seed_urls, "schedule": t.schedule, "max_pages": t.max_pages, "max_depth": t.max_depth,
            "active": t.active, "use_browser": t.use_browser, "last_run_at": _d(t.last_run_at),
            "next_run_at": _d(t.next_run_at), "access_note": t.institution.access_note}


def crawl_run(r: CrawlRun, full: bool = False) -> dict:
    d = {"id": r.id, "target_id": r.target_id, "institution": r.target.institution.name if r.target else None,
         "status": r.status, "started_at": _d(r.started_at), "finished_at": _d(r.finished_at),
         "pages_fetched": r.pages_fetched, "pages_unchanged": r.pages_unchanged, "pages_blocked": r.pages_blocked,
         "pages_failed": r.pages_failed, "profiles_found": r.profiles_found, "researchers_created": r.researchers_created,
         "researchers_updated": r.researchers_updated, "duplicates_flagged": r.duplicates_flagged, "error": r.error}
    if full:
        d["report"] = r.report
    return d
