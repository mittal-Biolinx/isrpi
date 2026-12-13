# ISRIP test report

Date: 13 December 2026. Everything below was actually run; nothing is projected.

## 1. Automated tests: 39 passed, 0 failed

`cd backend && python -m pytest -q tests/` → `39 passed in 31.6s`

The crawl and extraction tests run against a **fictional** institute website served locally by the
test suite (`backend/tests/fixtures/site/`, clearly labelled). The people in it do not exist. This
lets every rule be tested without touching real websites.

| Area | Tests | What is checked |
|---|---|---|
| Units | 12 | name cleaning, designation → role category, PI detection, obfuscated emails (`[at]`), ORCID checksum, link scoring, page classification, sitemap parsing, NL query parsing |
| Extraction | 5 | directory page, profile page, PhD scholars table, flat PDF staff list, LLM guard (a fake model's invented person is dropped because the name is not on the page) |
| Crawl | 5 | full crawl obeying robots.txt (`/private/` never fetched), unchanged pages skipped on re-crawl (conditional GET + hash), designation change sent to review instead of overwritten, person missing from source flagged "not seen" instead of deleted, never-run websites not auto-scheduled |
| API | 17 | login, role permissions (viewer cannot curate, sales-only commercial routes), dashboard counts equal database counts, 8 plain-English searches return the expected fictional people, lab search, Excel/CSV export with source column and export log, profile page, correction/removal request hides record, duplicate review merge and "different people", ORCID linking, Biolinx leads built only from commercially-usable sources, institution registry, crawl queue |

## 2. Web application build

`npm run build` (Next.js 16.5.1): compiled with no type errors; 20 routes generated.

## 3. One-command setup (Docker)

`docker compose up -d --build` on a clean machine (Linux, Docker 29.9):
- db, api, worker, web all started; api health check passed; `/api/health` → `{"ok":true}` through the web proxy.
- Login with the admin from `.env` worked. Dashboard returned 100 institutions, 0 researchers, 0 crawl runs (correct for an empty database).
- Re-running the seed did not duplicate rows (112 institution rows = 100 pilot + 12 parent agencies; 100 crawl targets; 16 sources; 113 taxonomy nodes).

**Bugs found and fixed during this test:**
1. The worker and API could both try to create tables at first start (crash in the worker). Fixed: worker and web wait for the API health check.
2. On first start the worker queued crawls for all 100 institutes on its own. Fixed: a website is never crawled until a person starts its first run; the schedule applies after that. Regression test added.
3. `ISRIP_CRAWL_DELAY` could be set below 5 s. Fixed: 5 s floor enforced.

## 4. Live crawl of real institutes: NOT YET RUN

The build environment can only reach a short allow-list of hosts (package registries, GitHub), so it
cannot reach Indian institute websites. When a crawl of CSIR-CDRI was queued there, the crawler
correctly refused to proceed: robots.txt could not be read, so the run was recorded as *blocked*
("robots.txt disallows or robots.txt unreadable") and nothing was fetched. That confirms the
fail-closed rule, but it is not a real-world test.

**Next step:** run the pilot crawl from your Mac (`docs/SETUP_GUIDE.md`, step 6) on 3 to 5
institutes, then 20 to 30. This section will be replaced with the actual numbers from those runs:
pages fetched / blocked / failed per institute, researchers found, review items, duplicates, and a
manual accuracy check of 50 random records against the source pages.

Earlier manual checks (12 December 2026, by fetching homepages) already found: NCBS serves a
bot-protection page, Bose Institute's robots.txt could not be read. Both are paused in the seed data
and will not be crawled.
