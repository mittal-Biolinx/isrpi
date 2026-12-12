# ISRIP technical blueprint (Stage 1)

India Scientific Research Intelligence Platform. Prepared for Biolinx Lab System Pvt. Ltd., 12 December 2026.
This file is the source of truth. The published web page is rendered from it.

**Status at a glance**
- The backend MVP is built and tested (38 automated tests pass): see `DEVLOG.md`.
- The 100 pilot institutions were each checked on 2026-12-12 against an official listing or the institute's own homepage: see `data/seed/pilot_institutions.csv`.
- 16 data sources are inventoried with access and licence notes: see `data/seed/data_sources.json`.
- **One decision is needed from Biolinx.** Two useful sources are licensed for non-commercial use only (ORCID public API and Shodhganga). See Risk R2 and section F.

---

## A. Product requirements

**Vision.** A source-attributed, continuously updated map of India's research community: institutions, departments, laboratories, scientists, faculty, PhD scholars and their research areas. It has two logically separate layers:

1. **National Research Directory.** It is independent and standalone, and could later be offered to universities, funders and industry.
2. **Biolinx Market Intelligence.** It reads the directory and maps documented research to Biolinx product lines. Its leads, CRM status and territories live only in `bx_` tables. Only `sales` and `admin` users can see this layer.

**Users and roles**

| Role | Can do |
|---|---|
| admin | Everything, including user management, audit log and export log |
| curator | Read, edit records, run crawls, resolve the review queue, export |
| viewer | Read and search only |
| sales | Read, Biolinx commercial layer, export leads |

**Functional requirements (MVP = Stage 2)**

| # | Requirement | Status |
|---|---|---|
| F1 | Login with role-based access | Built and tested |
| F2 | Institution registry with parent → child hierarchy (Ministry → Agency → Institute → Department/Lab) | Built and tested |
| F3 | Researcher database: multiple affiliations, designation history, A/B/C verification, confidence score | Built and tested |
| F4 | PhD scholar module: supervisor, co-supervisor, topic, thesis, years, status current/historical/unverified | Built and tested |
| F5 | Register a website URL for crawling, with a schedule | Built and tested |
| F6 | Crawler: robots.txt, sitemaps, link scoring, page classification, PDF text, change detection | Built and tested on a fixture site. Live pilot run: see the test report |
| F7 | AI extraction (Claude, JSON-schema output) with an anti-hallucination guard, plus a rule-based fallback | Built. LLM path unit-tested with a stub; a live LLM run needs an API key |
| F8 | Duplicate detection and merge only through review | Built and tested |
| F9 | Verification workflow and review queue | Built and tested (API). UI in progress |
| F10 | Natural-language and filtered search with taxonomy synonyms | Built and tested (8 example queries) |
| F11 | Excel/CSV export with source attribution, row limit and audit | Built and tested |
| F12 | Dashboard KPIs computed only from the database | Built and tested |
| F13 | Correction and removal requests (public form) | Built and tested |
| F14 | Biolinx product mapping, leads, territories, lead export | Built and tested |
| F15 | PDF reports | Pending (Stage 3) |
| F16 | Publication linking (OpenAlex/Crossref/PubMed) | Schema ready; connector pending (Stage 3) |
| F17 | Zoho CRM sync | Designed (section J and the integration note); not built |

**Non-functional requirements**
- Accuracy over volume. Never invent fields: a missing value stays null.
- Every fact cites its source URL, collection date and extraction method.
- Polite crawling. A host whose robots.txt cannot be read is skipped. Login pages, CAPTCHAs and bot walls are recorded as blocked and never bypassed.
- DPDP Act 2023 alignment (see Risk R5): professional information only, correction and erasure workflow, audit logs, export logs.
- Modular code: crawler, extraction, identity, search and commercial are separate services with small interfaces.

---

## B. System architecture

```
 Browser (Next.js web app) ──HTTPS──► FastAPI (REST, JWT, RBAC)
                                          │
              ┌───────────────────────────┼──────────────────────────────┐
              ▼                           ▼                              ▼
  Directory services               Quality services               Commercial service (Biolinx)
  • institutions / units           • identity matching            • product ↔ research mapping
  • researchers / PhD              • duplicate queue              • leads, territories, CRM status
  • taxonomy / search              • review queue, corrections    • writes bx_* tables only
              │                           │                              │
              └──────────────► PostgreSQL (directory schema │ commercial schema) ◄──────┘
                                          ▲
                Worker (job queue + scheduler) ──► Crawler engine
                                                   • Fetcher: robots, delay, ETag, hash, bot-wall detection
                                                   • Discovery: sitemap + scored links
                                                   • Classifier: directory / profile / scholars / historical
                                                   • Extractor: Claude (structured) → rule-based fallback; PDF text
                                                   • Snapshots (gzip, per content hash)
                External APIs (Stage 3): OpenAlex (CC0), Crossref, PubMed, ROR (CC0), ORCID (licence-dependent)
```

**Technology choices (evaluated)**

| Area | Prompt suggestion | MVP choice | Why |
|---|---|---|---|
| Frontend | Next.js, TS, Tailwind | Next.js + TypeScript + Tailwind | As suggested |
| API | FastAPI | FastAPI | As suggested |
| DB | PostgreSQL + pgvector | PostgreSQL (SQLite for tests) | pgvector is deferred until semantic search is needed. The schema is ready |
| Search | OpenSearch/Elasticsearch | SQL with taxonomy synonym expansion | At tens of thousands of records, SQL is fast and needs no extra server. The search service has one interface, so OpenSearch can replace it in Stage 4 |
| Crawler | Scrapy + Playwright | httpx + BeautifulSoup engine; Playwright flag per target | Fine control over politeness and change detection at pilot scale. A Scrapy port is possible later behind the same engine interface |
| Queue | Celery + Redis | DB-backed job table + worker | One less server for a non-technical operator. Celery is the scale-out path |
| AI | LLM extraction | Claude Opus 5.5 by default (configurable) | Structured JSON output; see the cost options in J |
| Hosting | AWS/Azure + Docker | Docker Compose on one VM (AWS Lightsail Mumbai) | Simplest to run and back up. Move to managed services at Stage 4 |

---

## C. Entity relationship model

```
Institution (self-parent: ministry/agency → institute)
  ├─< OrgUnit (department | centre | laboratory | group; self-parent)
  ├─< CrawlTarget ─< CrawlRun
  │        └─< CrawlPage (hash, ETag, snapshot, page_type) ─< Evidence
  └─< Affiliation >─ Researcher
          (designation, role_category, is_pi, is_current, valid_from/to, evidence)
Researcher ─< ResearcherSpecialisation >─ TaxonomyNode (self-parent)
Researcher ─< PhdRecord (as scholar)  ;  PhdRecord >─ Researcher (as supervisor)
Researcher ─< ResearcherPublication >─ Publication (DOI, OpenAlex, PMID)
DuplicateCandidate (a_id, b_id, score, reasons, status) · ReviewItem · CorrectionRequest
User · AuditLog · ExportLog · DataSource (licence, commercial_use_allowed)

Commercial (bx_)  BxProductCategory ─< BxResearchMapping
                  BxLead (institution, researcher?, relevance+evidence, territory, crm_status, assigned_to, zoho_id)
                  BxTerritory (states)
```

Key rules in the schema:
- **History is never overwritten.** A designation change closes the old affiliation (`is_current=false`, `valid_to`) and opens a new one. The review queue gets an item.
- **Verified data is protected.** If a crawl finds a different value for a field on a grade-A record, it creates a review item instead of overwriting.
- **Merges are reversible.** The losing record keeps `merged_into_id` and moves its affiliations; nothing is deleted.
- **Removal requests** set `suppressed` and clear the email and photo.

Full definitions: `backend/app/models.py`.

---

## D. National coverage strategy

1. **Seed from official parent lists.** Use the CSIR (37 labs), ICMR (28 institutes), BRIC (13 sites / 14 institutes), ICAR, DAE (13 aided institutions) and Ministry of Education lists. Each institute keeps the URL it was verified from.
2. **Pilot of 100** (section E), weighted to life sciences and biotech, with deliberately varied website platforms: .res.in, .ac.in, .gov.in, .nic.in, .org, ASP.NET, JavaScript-heavy sites and bot-protected sites.
3. **Expansion order (Stage 4).** Remaining CSIR/ICMR/ICAR institutes, then the other IITs, NITs and IISERs, then central universities (UGC list), then state agricultural and veterinary universities, then government medical colleges (NMC list), then state universities and state R&D departments.
4. **Institution identity.** Match institutions to ROR IDs (CC0 dump) for aliases and parent links, so we don't create duplicate institutions.
5. **Researcher enrichment.** OpenAlex authors by institution (ROR) add publications and topics, and help confirm identities. ORCID is used only within its licence.
6. **Partnerships before scraping** for INFLIBNET (VIDWAN, IRINS, Shodhganga) and DST NSTMIS. These hold the richest data but publish no reuse terms (or NC terms), so we ask in writing.

---

## E. 100 priority pilot institutions

The full table, with official website, verification evidence URL, people-page URL (where found), focus and access notes, is in `data/seed/pilot_institutions.csv`. Every site was checked on 2026-12-12.

| Group | Count | Verified from |
|---|---|---|
| CSIR national laboratories | 19 | csir.res.in/en/csir-labs-unit |
| ICMR institutes | 15 | icmr.gov.in/Institutes |
| DBT / BRIC institutes | 14 | rcb.res.in/i3c/about-bric.php, dbtindia.gov.in |
| ICAR institutes and deemed universities | 12 | icar.org.in institute and deemed-university pages |
| DAE units and aided institutions | 8 | dae.gov.in aided-institutions page; homepages |
| IISc, IITs (9), IISERs (7) | 17 | ISTI vaccine-institute list; homepages |
| DST autonomous institutes | 5 | homepages; dst.gov.in |
| Central universities | 5 | homepages |
| Other national (ICGEB, AIIMS, Pasteur Institute, Haffkine, NIPER) | 5 | ISTI list; homepages |

**Access findings already recorded.**
- NCBS (ncbs.res.in) served a bot-protection "Access Denied" page. It is disabled for crawling until permission is obtained.
- Bose Institute and the ISTI portal: robots.txt could not be read, so they are skipped (fail-closed).
- BARC and IGCAR publish no scientist directory on the homepage.
- The ICMR list links NIMR to its Hindi subdomain.

---

## F. Data source inventory

| Source | Access / API | Licence and reuse | Count (verified) | Plan |
|---|---|---|---|---|
| Official institution websites | Polite crawl | Factual professional information; check each site | – | **Primary source** |
| OpenAlex | REST API with free key ($1/day free usage; paid plans from $5,000/yr) | **CC0** | – | Publications, topics, co-authors |
| ROR | API + Zenodo dump | **CC0** | – | Institution IDs and hierarchy |
| Crossref | REST; polite pool 10 req/interval, concurrency 3 | Metadata openly shared | – | DOI metadata |
| PubMed E-utilities | 3 req/s (10 with key) | Citations reusable; abstracts may carry copyright | – | Biomedical publications |
| ORCID | Public API 12 req/s; 25k/day anonymous, 100k/day with client ID | **Non-commercial only** for the public API; commercial use needs ORCID membership | – | Directory only, unless Biolinx joins ORCID |
| Shodhganga (INFLIBNET) | OAI-PMH | **CC BY-NC-SA 4.0** | 5.31 lakh theses from 770 universities (30 Apr 2024, INFLIBNET brochure) | PhD/supervisor data for the directory only; not for the Biolinx layer |
| VIDWAN (INFLIBNET) | Web UI only | No reuse terms published | Not published | Seek written permission |
| IRINS (INFLIBNET) | Per-institution portals | Not stated | Not published | Seek permission; check each instance's robots.txt |
| NSTMIS R&D directory (DST) | Search UI, 2018 edition | Not stated on page | Not stated | Request data from DST |
| India S&T portal | Web UI | robots.txt unreadable to us | – | Manual reference only |
| CSIR / ICMR / BRIC / ICAR / DAE lists | Official pages | Government sites | 37 / 28 / 13 / – / 13 | Used for the seed list |

Each source's `commercial_use_allowed` flag is stored in the database. The Biolinx lead builder skips any researcher whose evidence came from a source without that flag.

---

## G. Web crawler technical architecture

1. **Register** an institution website (Admin → Institutions or Crawler). Optional seed URLs. Schedule: daily, weekly, monthly or manual. Limits on pages and depth.
2. **Robots and politeness.** Fetch robots.txt once per host. A 404 means no rules. A 5xx, timeout, 401 or 403 means skip the host. The client respects Crawl-delay, waits at least 5 s per host by default, and sends an identifying User-Agent.
3. **Discovery.** It starts from robots-declared or /sitemap.xml URLs, which are scored, plus the homepage. A priority queue orders links by anchor and URL vocabulary: faculty, scientists, people, scholars, PhD, laboratories, departments. Negative terms are tenders, recruitment, news, gallery and login. Links from a directory page whose anchor looks like a person's name get a boost.
4. **Fetch.** Conditional GET with ETag and Last-Modified, a SHA-256 content hash and a size cap. Bot walls, CAPTCHAs and login forms are detected, recorded as blocked and **not bypassed**.
5. **Classify each page:** directory, profile, phd_list, historical (former, retired, alumni), department, laboratory or other. PDFs go through text extraction first. OCR is not automatic: scanned PDFs are flagged.
6. **Extract** with Claude using JSON-schema output when enabled. Otherwise, or on failure, use the rule-based extractor.
7. **Ingest** through the identity engine (section H), then classify into the taxonomy.
8. **Change detection.** Unchanged pages are not re-processed, but the people on them are marked as seen. Changed pages produce designation-change and "not seen on source" review items. 404 and 410 responses are logged as broken URLs.
9. **Snapshots.** Every fetched version is stored as a gzip file under its hash.
10. **Run report:** pages fetched, unchanged, blocked and failed; new and updated researchers; duplicates flagged; page types.

---

## H. AI extraction and verification workflow

```
page ─► classifier ─► Claude extractor (JSON schema; copy verbatim; null if absent)
                         │ guard: drop any person whose name is not literally on the page
                         │ guard: drop e-mails not literally on the page
                         ▼
                    rule-based fallback (no key / error / refusal)
                         ▼
          identity engine:
            same ORCID ─► same person
            same official e-mail ─► same person
            same institution + identical name ─► update
            similar name or other institution ─► NEW record + DuplicateCandidate (never auto-merge)
                         ▼
          confidence = source type + designation + e-mail on institute domain + interests + profile URL + ORCID
          < 0.5 ─► review queue
                         ▼
          verification grade:
            A  officially verified (curator action, or later an institutional data agreement)
            B  extracted from an identifiable public source (default)
            C  historical (former/retired pages) or needs review
```

E-mails are kept only when published on the institution's own domain. Personal webmail is dropped. Phone numbers and home addresses are never stored.

---

## I. Application wireframes

The live screens are in the Next.js app (`frontend/`). The layout is a left navigation with 17 sections and a top bar (search, user, role):

- **Dashboard:** KPI tiles (researchers, verified A, institutions, departments, labs, PhD, scientists, PIs, awaiting review, crawler success rate), state bars, agency bars, discipline bars and recent updates.
- **Researcher directory:** a plain-English search box with an "interpreted as" line, filter chips, a results table (name, designation, institution, state, specialisations, grade, source link) and an Export button.
- **Researcher profile:** header, current and past affiliations (each with its evidence quote and link), specialisations with reasoning, PhD links, IDs and a "request correction" link.
- **Institutions:** a filterable table, then a detail page with hierarchy, departments and labs, researchers and the crawl target.
- **Crawler management:** targets with schedule and last run, a Run button, and a run report with a page list showing type, status and block reasons.
- **Data verification:** tabs for the review queue, duplicate pairs (side by side, merge or distinct) and correction requests.
- **Commercial intelligence (sales/admin only):** a lead table with categories, evidence and territory, a CRM status editor, an export button and the product mapping.
- **Data sources, Reports, Administration** (users, audit log, export log).

---

## J. Technology and infrastructure cost estimate

Prices were checked on 2026-12-12. Amounts are USD per month unless marked.

| Item | Pilot (100 institutions) | Stage 4 (≈1,500 institutions) |
|---|---|---|
| App server: AWS Lightsail Linux, Mumbai | 8 GB / 2 vCPU bundle **$44** | 16 GB / 4 vCPU bundle **$84** |
| Managed PostgreSQL: Lightsail DB | Optional; the pilot runs Postgres in Docker on the same server | 4 GB HA **$120** |
| Backups / snapshots | ≈ $5 | ≈ $20 |
| Domain + TLS | ≈ $1 (TLS is free with Let's Encrypt) | ≈ $1 |
| OpenAlex API | Free tier ($1/day usage) | Member plan $5,000/yr if needed |
| **LLM extraction: Claude Opus 5.5** ($4 / $20 per M tokens) | ≈ 6,000 pages × ~$0.10 = **≈ $600 one-time**, then ≈ $120/mo for changed pages | ≈ $9,000 one-time, ≈ $1,800/mo |
| LLM alternative: Claude Haiku 5.5 ($0.10 / $0.50 per M tokens) | ≈ **$15 one-time**, ≈ $3/mo | ≈ $225 one-time, ≈ $45/mo |
| No-LLM mode (rule-based only) | $0 | $0 |

Assumptions: about 15k input and 2k output tokens per people page; about 60 people pages per institution; about 20% of pages change each month. LLM prices are from Anthropic's published rates. The model is set by one variable (`ISRIP_LLM_MODEL`). **Recommendation:** run the pilot with the rule-based extractor plus Opus 5.5 on pages where the rule-based extractor finds nothing. Then compare accuracy against Haiku 5.5 on a sample before choosing the model for scale.

---

## K. Development timeline and team

| Stage | Weeks | Output |
|---|---|---|
| 1 Research & architecture | done | This blueprint, seed list, source inventory |
| 2 MVP | 1–3 | Backend (done) · web UI · Docker deploy · first pilot crawl |
| 3 Testing & enrichment | 4–7 | Accuracy test on 20–30 institutions with manual gold sample · OpenAlex/ROR connectors · PDF reports · Playwright for JS sites |
| 4 National expansion | 8–20 | +1,400 institutions in waves · OpenSearch · Celery workers · managed Postgres |
| 5 Biolinx integration | 12–16 (parallel) | Zoho CRM sync · territory/sales assignment · commercial reports |

Suggested team after the MVP: 1 full-stack engineer (part-time is enough for operations), 1 data curator per 300 institutions for review-queue work, and a legal/DPDP adviser (a few hours for the privacy notice and data-sharing requests). An Anthropic API key and an AWS account are needed.

---

## L. Risk register

| # | Risk | Area | Likelihood / impact | Mitigation |
|---|---|---|---|---|
| R1 | Sites block crawling (robots, bot walls such as NCBS, JS-only sites) | Accessibility | High / Medium | Fail-closed robots handling; never bypass; ask institutions for permission or data; Playwright only where permitted; public APIs (OpenAlex) for coverage |
| R2 | **Non-commercial licences** (ORCID public API, Shodhganga CC BY-NC-SA) contaminate the commercial layer | Data rights | High / High | Per-source `commercial_use_allowed` flag enforced in the lead builder; ORCID membership or written permission before commercial use. **Decision needed from Biolinx** |
| R3 | VIDWAN/IRINS/NSTMIS publish no reuse terms | Data rights | Medium / Medium | Not crawled; written requests to INFLIBNET and DST |
| R4 | Wrong person merged, or a stale person shown as current | Accuracy | Medium / High | No name-only merges; duplicate review; A/B/C grades; "not seen on source" review; history kept |
| R5 | DPDP Act 2023 obligations. The DPDP Rules were notified 14 Nov 2025 with an 18-month phased timeline | Data protection | Medium / High | Professional data only; privacy notice and purpose statement; correction/removal workflow (built); audit and export logs (built); retention policy; legal review before go-live and before any outreach use |
| R6 | LLM hallucinations | Accuracy | Medium / High | JSON schema; verbatim-presence guard for names and e-mails; rule-based fallback; confidence scores; review queue |
| R7 | LLM cost overrun at national scale | Operating cost | Medium / Medium | Change detection (only changed pages); model choice per budget; no-LLM mode |
| R8 | Scale beyond one server | Scalability | Low (pilot) / Medium | Stateless API; DB-backed jobs move to Celery; search moves to OpenSearch; managed Postgres |
| R9 | Commercial layer perceived as a sales database built from researcher data | Reputation | Medium / Medium | Logical separation; relevance labelled as indicator only; no automated outreach; export logs |
| R10 | Institution website restructures break extraction | Accuracy | High / Low | Monthly re-crawl, broken-URL reports, generic classifier instead of per-site rules |
