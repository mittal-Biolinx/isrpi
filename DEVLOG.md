# ISRIP development log

Legend: ✅ built and tested · 🟡 built, not yet tested on real data · ⬜ not started

## Stage 1: Blueprint ✅
A–L in `docs/BLUEPRINT.md` (published page: blueprint.html). 100 pilot institutions with official sites and evidence: `data/seed/pilot_institutions.csv`. 16 data sources with licence notes: `data/seed/data_sources.json`.

## Stage 2: MVP
| Module | Status | Notes |
|---|---|---|
| Login, roles (admin/curator/viewer/sales), audit log | ✅ | JWT, bcrypt |
| Admin dashboard | ✅ | all figures from DB queries |
| Institution registry + website registration | ✅ | 100 pilot seeded; add/edit via API and screens |
| Researcher DB, PhD DB, departments, labs | ✅ | evidence on every record; grades A/B/C; official email + office phone as published |
| Crawler (robots, delay, conditional GET, snapshots, sitemaps, link scoring, bot-wall detection) | ✅ on test site · 🟡 real sites | |
| Extraction: rule-based | ✅ on test site · 🟡 real sites | |
| Extraction: Claude | ✅ guard tested with fake model · 🟡 needs API key | |
| PDF staff lists | ✅ text PDFs; no OCR for scanned PDFs | |
| Duplicate detection + review | ✅ | never merges on name alone; reversible |
| Verification queue, change detection, corrections/removal | ✅ | |
| Plain-English search + filters | ✅ | |
| Excel/CSV export with sources | ✅ | 5000-row cap, logged |
| Web screens (19) | ✅ build · 🟡 not yet used by a real person | |
| Docker one-command setup | ✅ | |
| Publications | ⬜ | OpenAlex (CC0) connector planned |

## Stage 3: Testing
✅ automated (39 tests) and Docker smoke test · ⬜ live pilot crawl (see `docs/TEST_REPORT.md`)

## Stage 4: National expansion (started)
- ✅ 13 Dec: list of 3,749 Indian research institutions from OpenAlex/ROR (CC0), ranked research-active labs first, in 38 Excel batches of 100 (data/institution_batches). Owner fills in researcher-page links; the app imports them (Crawler > Import institution list). Tested; nothing auto-runs.
- ✅ 13 Dec: departments. Several pages per institute (extra rows or several links per cell, optional department name); researchers get the department of the page they were found on; page allowance grows with the number of department pages. "Find department pages" job visits each website (robots.txt, 5 s delay) and returns the batch with department rows filled in; rules checked against the real IIT Delhi and IARI sites.
Plan in blueprint section D. Needs: Celery/Redis workers, PostgreSQL full-text search, server deployment.

## Stage 5: Biolinx layer
| Module | Status |
|---|---|
| Product categories, research→product mapping (20 rules), territories | ✅ |
| Leads (researcher and institution level) with evidence, status, follow-up, assignment | ✅ |
| Leads export | ✅ |
| Zoho CRM integration | ⬜ designed: `docs/ZOHO_INTEGRATION.md` |

## Open decisions for the owner
- ORCID / Shodhganga are non-commercial: use in directory only, or seek licences.
- AI extraction model and budget (Opus 5.5 vs Haiku 5.5 vs rules only).
