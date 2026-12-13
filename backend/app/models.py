"""Relational model.

Two logically separate layers:
  * Directory layer (no prefix): institutions, researchers, evidence, crawl state.
    This is the independent national research directory.
  * Commercial layer (table prefix ``bx_``): Biolinx product mapping and leads.
    It only *references* directory ids and is reachable only by users with the
    ``sales``/``admin`` role. In production the bx_ tables live in their own
    Postgres schema with their own DB role (see docs/blueprint/03-database.md).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String,
                        Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


class TS:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


# ---------------------------------------------------------------- security
class User(TS, Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="viewer")  # admin|curator|viewer|sales
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(60))
    entity: Mapped[str] = mapped_column(String(60), default="")
    entity_id: Mapped[str] = mapped_column(String(60), default="")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)


# ---------------------------------------------------------------- reference
class DataSource(TS, Base):
    """Inventory of external data sources with access/licensing notes."""
    __tablename__ = "data_sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    organisation: Mapped[str] = mapped_column(String(255), default="")
    url: Mapped[str] = mapped_column(String(500), default="")
    data: Mapped[str] = mapped_column(Text, default="")
    access: Mapped[str] = mapped_column(Text, default="")
    api: Mapped[str] = mapped_column(Text, default="")
    bulk: Mapped[str] = mapped_column(Text, default="")
    crawl_restrictions: Mapped[str] = mapped_column(Text, default="")
    license: Mapped[str] = mapped_column(Text, default="")
    update_frequency: Mapped[str] = mapped_column(String(120), default="")
    record_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    count_note: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(40), default="")
    evidence: Mapped[list] = mapped_column(JSON, default=list)
    commercial_use_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    checked_on: Mapped[str] = mapped_column(String(20), default="")


class TaxonomyNode(Base):
    __tablename__ = "taxonomy_nodes"
    id: Mapped[int] = mapped_column(primary_key=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("taxonomy_nodes.id"), nullable=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    synonyms: Mapped[list] = mapped_column(JSON, default=list)
    parent: Mapped[TaxonomyNode | None] = relationship(remote_side=[id])


# ---------------------------------------------------------------- institutions
class Institution(TS, Base):
    __tablename__ = "institutions"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(300), index=True)
    short_name: Mapped[str] = mapped_column(String(60), default="", index=True)
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("institutions.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(120), default="")   # e.g. National laboratory
    agency: Mapped[str] = mapped_column(String(120), default="")     # e.g. CSIR, ICMR
    ministry: Mapped[str] = mapped_column(String(160), default="")
    website: Mapped[str] = mapped_column(String(500), default="")
    domain: Mapped[str] = mapped_column(String(200), default="", index=True)
    address: Mapped[str] = mapped_column(Text, default="")
    city: Mapped[str] = mapped_column(String(120), default="", index=True)
    state: Mapped[str] = mapped_column(String(120), default="", index=True)
    pincode: Mapped[str] = mapped_column(String(10), default="")
    disciplines: Mapped[list] = mapped_column(JSON, default=list)
    directory_url: Mapped[str] = mapped_column(String(500), default="")
    official_contact: Mapped[str] = mapped_column(Text, default="")
    ror_id: Mapped[str] = mapped_column(String(60), default="")
    source_url: Mapped[str] = mapped_column(String(500), default="")  # where the website was verified
    is_pilot: Mapped[bool] = mapped_column(Boolean, default=False)
    pilot_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    access_note: Mapped[str] = mapped_column(Text, default="")
    last_crawled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)

    parent: Mapped[Institution | None] = relationship(remote_side=[id])
    units: Mapped[list[OrgUnit]] = relationship(back_populates="institution", cascade="all, delete-orphan")


class OrgUnit(TS, Base):
    """Department / research centre / laboratory / research group inside an institution."""
    __tablename__ = "org_units"
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey("institutions.id"), index=True)
    parent_unit_id: Mapped[int | None] = mapped_column(ForeignKey("org_units.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(30), default="department")  # department|centre|laboratory|group
    name: Mapped[str] = mapped_column(String(300))
    url: Mapped[str] = mapped_column(String(500), default="")
    source_url: Mapped[str] = mapped_column(String(500), default="")
    institution: Mapped[Institution] = relationship(back_populates="units")
    __table_args__ = (UniqueConstraint("institution_id", "kind", "name"),)


# ---------------------------------------------------------------- evidence
class Evidence(Base):
    """A piece of source evidence backing one or more facts."""
    __tablename__ = "evidence"
    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(String(1000))
    source_type: Mapped[str] = mapped_column(String(40))  # official_site|api|pdf|manual|demo
    data_source_key: Mapped[str] = mapped_column(String(60), default="institution_sites")
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    content_hash: Mapped[str] = mapped_column(String(64), default="")
    snippet: Mapped[str] = mapped_column(Text, default="")
    extraction_method: Mapped[str] = mapped_column(String(40), default="")  # heuristic|llm|manual|api
    page_id: Mapped[int | None] = mapped_column(ForeignKey("crawl_pages.id"), nullable=True)


# ---------------------------------------------------------------- researchers
class Researcher(TS, Base):
    __tablename__ = "researchers"
    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(300), index=True)
    name_key: Mapped[str] = mapped_column(String(300), index=True)  # normalised for matching
    name_variants: Mapped[list] = mapped_column(JSON, default=list)
    honorific: Mapped[str] = mapped_column(String(30), default="")
    qualifications: Mapped[list] = mapped_column(JSON, default=list)
    highest_qualification: Mapped[str | None] = mapped_column(String(60), nullable=True)
    phd_status: Mapped[str | None] = mapped_column(String(30), nullable=True)  # completed|pursuing|null
    experience_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    research_interests: Mapped[str | None] = mapped_column(Text, nullable=True)
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    orcid: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    scholar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    profile_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    official_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Office / landline number exactly as published on the official page (never mobile or residence).
    official_phone: Mapped[str | None] = mapped_column(String(100), nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)  # only if lawful
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    # A = officially verified, B = extracted from identifiable public source, C = historical / needs review
    verification: Mapped[str] = mapped_column(String(1), default="B", index=True)
    record_status: Mapped[str] = mapped_column(String(20), default="current", index=True)  # current|historical|unverified|removed
    employment_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    primary_evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id"), nullable=True)
    merged_into_id: Mapped[int | None] = mapped_column(ForeignKey("researchers.id"), nullable=True)
    suppressed: Mapped[bool] = mapped_column(Boolean, default=False)  # removal request honoured
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)

    affiliations: Mapped[list[Affiliation]] = relationship(
        back_populates="researcher", cascade="all, delete-orphan", foreign_keys="Affiliation.researcher_id")
    specialisations: Mapped[list[ResearcherSpecialisation]] = relationship(
        back_populates="researcher", cascade="all, delete-orphan")
    primary_evidence: Mapped[Evidence | None] = relationship()


ROLE_CATEGORIES = [
    "permanent_scientist", "principal_scientist", "research_officer", "professor",
    "associate_professor", "assistant_professor", "phd_scholar", "jrf", "srf", "postdoc",
    "project_scientist", "research_associate", "technical_officer", "lab_head",
    "principal_investigator", "research_director", "other",
]


class Affiliation(TS, Base):
    __tablename__ = "affiliations"
    id: Mapped[int] = mapped_column(primary_key=True)
    researcher_id: Mapped[int] = mapped_column(ForeignKey("researchers.id"), index=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey("institutions.id"), index=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("org_units.id"), nullable=True)
    designation: Mapped[str | None] = mapped_column(String(200), nullable=True)
    role_category: Mapped[str] = mapped_column(String(40), default="other", index=True)
    is_pi: Mapped[bool] = mapped_column(Boolean, default=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id"), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    researcher: Mapped[Researcher] = relationship(back_populates="affiliations", foreign_keys=[researcher_id])
    institution: Mapped[Institution] = relationship()
    unit: Mapped[OrgUnit | None] = relationship()
    evidence: Mapped[Evidence | None] = relationship()


class ResearcherSpecialisation(Base):
    __tablename__ = "researcher_specialisations"
    id: Mapped[int] = mapped_column(primary_key=True)
    researcher_id: Mapped[int] = mapped_column(ForeignKey("researchers.id"), index=True)
    node_id: Mapped[int] = mapped_column(ForeignKey("taxonomy_nodes.id"), index=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    matched_terms: Mapped[list] = mapped_column(JSON, default=list)
    reasoning: Mapped[str] = mapped_column(Text, default="")
    method: Mapped[str] = mapped_column(String(30), default="keyword")
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id"), nullable=True)
    researcher: Mapped[Researcher] = relationship(back_populates="specialisations")
    node: Mapped[TaxonomyNode] = relationship()
    __table_args__ = (UniqueConstraint("researcher_id", "node_id"),)


class PhdRecord(TS, Base):
    __tablename__ = "phd_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    scholar_id: Mapped[int] = mapped_column(ForeignKey("researchers.id"), index=True)
    institution_id: Mapped[int | None] = mapped_column(ForeignKey("institutions.id"), nullable=True)
    university_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("org_units.id"), nullable=True)
    lab_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    supervisor_id: Mapped[int | None] = mapped_column(ForeignKey("researchers.id"), nullable=True)
    supervisor_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    co_supervisor_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    topic: Mapped[str | None] = mapped_column(Text, nullable=True)
    thesis_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    registration_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expected_completion_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="unverified")  # current|completed|historical|unverified
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id"), nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    scholar: Mapped[Researcher] = relationship(foreign_keys=[scholar_id])
    supervisor: Mapped[Researcher | None] = relationship(foreign_keys=[supervisor_id])
    institution: Mapped[Institution | None] = relationship()
    evidence: Mapped[Evidence | None] = relationship()


class Publication(TS, Base):
    __tablename__ = "publications"
    id: Mapped[int] = mapped_column(primary_key=True)
    doi: Mapped[str | None] = mapped_column(String(200), nullable=True, unique=True)
    openalex_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    pmid: Mapped[str | None] = mapped_column(String(20), nullable=True)
    title: Mapped[str] = mapped_column(Text)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    venue: Mapped[str | None] = mapped_column(String(300), nullable=True)
    source_key: Mapped[str] = mapped_column(String(40), default="")


class ResearcherPublication(Base):
    __tablename__ = "researcher_publications"
    id: Mapped[int] = mapped_column(primary_key=True)
    researcher_id: Mapped[int] = mapped_column(ForeignKey("researchers.id"), index=True)
    publication_id: Mapped[int] = mapped_column(ForeignKey("publications.id"), index=True)
    author_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    match_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    __table_args__ = (UniqueConstraint("researcher_id", "publication_id"),)


# ---------------------------------------------------------------- crawler
class CrawlTarget(TS, Base):
    """A registered website URL for an institution."""
    __tablename__ = "crawl_targets"
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey("institutions.id"), index=True)
    start_url: Mapped[str] = mapped_column(String(1000))
    seed_urls: Mapped[list] = mapped_column(JSON, default=list)  # optional known directory pages
    seed_labels: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # {seed url: department name}
    schedule: Mapped[str] = mapped_column(String(20), default="monthly")  # manual|daily|weekly|monthly
    max_pages: Mapped[int] = mapped_column(Integer, default=500)
    max_depth: Mapped[int] = mapped_column(Integer, default=4)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    use_browser: Mapped[bool] = mapped_column(Boolean, default=False)  # Playwright, where permitted
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    institution: Mapped[Institution] = relationship()


class CrawlRun(Base):
    __tablename__ = "crawl_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("crawl_targets.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|running|done|failed
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pages_fetched: Mapped[int] = mapped_column(Integer, default=0)
    pages_unchanged: Mapped[int] = mapped_column(Integer, default=0)
    pages_blocked: Mapped[int] = mapped_column(Integer, default=0)
    pages_failed: Mapped[int] = mapped_column(Integer, default=0)
    profiles_found: Mapped[int] = mapped_column(Integer, default=0)
    researchers_created: Mapped[int] = mapped_column(Integer, default=0)
    researchers_updated: Mapped[int] = mapped_column(Integer, default=0)
    duplicates_flagged: Mapped[int] = mapped_column(Integer, default=0)
    report: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(Text, default="")
    target: Mapped[CrawlTarget] = relationship()


class CrawlPage(TS, Base):
    __tablename__ = "crawl_pages"
    id: Mapped[int] = mapped_column(primary_key=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("crawl_targets.id"), index=True)
    url: Mapped[str] = mapped_column(String(1000))
    page_type: Mapped[str] = mapped_column(String(30), default="unknown")
    page_score: Mapped[float] = mapped_column(Float, default=0.0)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content_type: Mapped[str] = mapped_column(String(100), default="")
    content_hash: Mapped[str] = mapped_column(String(64), default="")
    etag: Mapped[str] = mapped_column(String(200), default="")
    # Version of the extraction rules last applied to this page; pages are re-read when the rules improve.
    extractor_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_modified: Mapped[str] = mapped_column(String(100), default="")
    title: Mapped[str] = mapped_column(String(500), default="")
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    robots_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    error: Mapped[str] = mapped_column(Text, default="")
    snapshot_path: Mapped[str] = mapped_column(String(500), default="")
    gone: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (UniqueConstraint("target_id", "url"),)


class Job(Base):
    """Minimal DB-backed job queue (Celery/Redis is the scale-out path)."""
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------- quality
class DuplicateCandidate(TS, Base):
    __tablename__ = "duplicate_candidates"
    id: Mapped[int] = mapped_column(primary_key=True)
    entity: Mapped[str] = mapped_column(String(20), default="researcher")  # researcher|institution
    a_id: Mapped[int] = mapped_column(Integer, index=True)
    b_id: Mapped[int] = mapped_column(Integer, index=True)
    score: Mapped[float] = mapped_column(Float)
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)  # pending|merged|distinct
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    __table_args__ = (UniqueConstraint("entity", "a_id", "b_id"),)


class ReviewItem(TS, Base):
    __tablename__ = "review_queue"
    id: Mapped[int] = mapped_column(primary_key=True)
    entity: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[int] = mapped_column(Integer, index=True)
    reason: Mapped[str] = mapped_column(String(60))  # low_confidence|not_seen|designation_change|duplicate|correction
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="open", index=True)  # open|resolved|dismissed
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")


class CorrectionRequest(TS, Base):
    """Public correction / removal requests (DPDP: right to correction & erasure)."""
    __tablename__ = "correction_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    researcher_id: Mapped[int | None] = mapped_column(ForeignKey("researchers.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(20))  # correction|removal|source_review
    requester_name: Mapped[str] = mapped_column(String(200))
    requester_email: Mapped[str] = mapped_column(String(255))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    resolution: Mapped[str] = mapped_column(Text, default="")


class ExportLog(Base):
    __tablename__ = "export_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    layer: Mapped[str] = mapped_column(String(20), default="directory")
    fmt: Mapped[str] = mapped_column(String(10))
    filters: Mapped[dict] = mapped_column(JSON, default=dict)
    rows: Mapped[int] = mapped_column(Integer, default=0)


# ---------------------------------------------------------------- commercial layer (Biolinx)
class BxProductCategory(TS, Base):
    __tablename__ = "bx_product_categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")


class BxResearchMapping(TS, Base):
    """Research activity -> product relevance (an indicator, never proof of intent)."""
    __tablename__ = "bx_research_mappings"
    id: Mapped[int] = mapped_column(primary_key=True)
    activity: Mapped[str] = mapped_column(String(200))
    taxonomy_slug: Mapped[str] = mapped_column(String(120), default="")
    trigger_terms: Mapped[list] = mapped_column(JSON, default=list)
    product_category_id: Mapped[int] = mapped_column(ForeignKey("bx_product_categories.id"))
    application: Mapped[str] = mapped_column(Text, default="")
    product_category: Mapped[BxProductCategory] = relationship()


class BxTerritory(TS, Base):
    __tablename__ = "bx_territories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    states: Mapped[list] = mapped_column(JSON, default=list)


class BxLead(TS, Base):
    __tablename__ = "bx_leads"
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey("institutions.id"), index=True)
    researcher_id: Mapped[int | None] = mapped_column(ForeignKey("researchers.id"), nullable=True)
    relevance: Mapped[list] = mapped_column(JSON, default=list)  # [{category, activity, terms, evidence_url}]
    score: Mapped[float] = mapped_column(Float, default=0.0)
    territory_id: Mapped[int | None] = mapped_column(ForeignKey("bx_territories.id"), nullable=True)
    crm_status: Mapped[str] = mapped_column(String(30), default="new")  # new|qualified|disqualified|in_crm
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    follow_up_status: Mapped[str] = mapped_column(String(30), default="none")
    notes: Mapped[str] = mapped_column(Text, default="")
    zoho_record_id: Mapped[str] = mapped_column(String(60), default="")
    institution: Mapped[Institution] = relationship()
    researcher: Mapped[Researcher | None] = relationship()
    territory: Mapped[BxTerritory | None] = relationship()
    __table_args__ = (UniqueConstraint("institution_id", "researcher_id"),)


Index("ix_aff_inst_current", Affiliation.institution_id, Affiliation.is_current)
