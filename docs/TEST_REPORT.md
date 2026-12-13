# ISRIP test report

Date: 13 December 2026. Everything below was actually run; nothing is projected.

## 1. Automated tests: 71 passed, 0 failed (on SQLite and on PostgreSQL)

`cd backend && python -m pytest -q tests/` → `40 passed`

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

## 3b. Bug found by the owner on 13 Dec: directory search failed with error 500

Every search, even an empty one, failed on the Mac. Cause: the query asked PostgreSQL for distinct
researcher rows, and PostgreSQL cannot compare JSON columns. The automated tests used SQLite, which
allows this, so they did not catch it. Fixed by de-duplicating on the researcher id. The whole test
suite now also runs against a real PostgreSQL database (46 passed). Also, generic or misspelled requests
such as "show all reseacher name in directory" now list everyone instead of searching for those words.

## 4. Live crawl of real institutes: first results (13 December 2026, run on the owner's Mac)

Read from the Crawler management screen (photo). Runs #5 (BRIC-NCCS) and #6 (BRIC-CDFD) were still running.

| Run | Institute | Pages fetched / unchanged / blocked / failed | Profile sightings | New / updated* | Duplicate pairs flagged |
|---|---|---|---|---|---|
| #1 | CSIR-National Chemical Laboratory | 0 / 0 / 1 / 0 | 0 | 0 / 0 | 0 |
| #2 | CSIR-Central Salt and Marine Chemicals Research Institute | 104 / 0 / 0 / 0 | 326 | 186 / 140 | 19 |
| #3 | ICMR-National Institute of Nutrition | 0 / 0 / 0 / 1 | 0 | 0 / 0 | 0 |
| #4 | ICMR-National Institute of Translational Virology and AIDS Research | 36 / 0 / 0 / 0 | 82 | 35 / 47 | 3 |

\* **Counting bug found:** on a first run nobody can be "updated". The 140 and 47 were people seen a second
time in the same run (once on a staff list, again on their own profile page). The real number of
researchers is the "new" figure (186 and 35). Fixed: runs now count each person once. Regression
test added.

**NCL blocked:** robots.txt could not be read. An independent fetch on 13 Dec also could not read
`ncl-india.org/robots.txt`. Under the rules, an unreadable robots.txt means "do not crawl", so this
is correct. Added: one retry before giving up, and the run report now says exactly why
(timeout, server error, or refused).

**NIN failed:** the homepage fetch failed on the Mac. An independent fetch on 13 Dec loaded the homepage
and found a "Scientists' Profile" page (`nin.res.in/scientistprofiles.html`). Likely a slow or dropped
connection. Added: one retry on dropped or timed-out connections, a 30 s timeout (was 20 s), and the
scientist page as a direct starting point for NIN.

**Final results of the first batch (later photo):** #5 BRIC-NCCS: 200 pages (page budget reached), 21 failed,
1,522 profile sightings, 489 new, 154 duplicate pairs. #6 BRIC-CDFD: 0/0/0/1 (failed on the homepage).

**NCCS over-count: extraction bug found and fixed.** An independent check of NCCS pages (13 Dec) shows a
29-scientist faculty list and a ~151-row "Research Fellows" table with columns *Name / Designation /
Research Group Affiliation*. The extractor read every name-like cell, so each supervisor in the
"Research Group" column also became a separate "person", and was even marked as a scholar. It also saved
administrative staff (separate NCCS page) as researchers. Fixes: tables are now read column by column
(one person per row, the group/supervisor column is linked as supervisor and never creates a person);
administrative and support posts are skipped and counted in the run report. Tests added with fictional
data. The NCCS data already collected contains these wrong records, so a clean re-crawl is advised.

**CDFD failed:** the seed list had `http://www.cdfd.org.in/`; the site serves https. Corrected, and CDFD's
"Faculty and scientists" page (`cdfd.org.in/people-page-details/1`) added as a starting point. Twelve
other seed addresses are plain http; the crawler now retries any failing http:// address on https://.

**Contacts (owner feedback 13 Dec): emails and phones were missing.** Checked two CSMCRI profile pages
(node/3111, node/10740). Causes: (1) CSIR staff e-mails on `csir.res.in` were dropped because only the
institute's own domain was accepted; (2) one-person "Contact Details" pages without a "research interests"
section were not recognised as profiles; (3) phone numbers were not extracted at all. Fixes: institutional
e-mails on Indian government/academic domains are kept (free-mail still dropped); contact-style profile pages
recognised; office/landline numbers stored exactly as published (e.g. "241422", no area code added), mobile,
fax and residence numbers never collected; both shown in the directory, profile and all exports. Pages are
re-read automatically when extraction rules change. Tests added with fictional pages modelled on that layout.

**Second batch (owner export, 922 records, 13 Dec): only ~60 had e-mails.** Analysis of the export:
173 "researchers" came from CSMCRI's *Our Clients* page (a table of companies licensing technology: wrong),
19 from IICT's staff-club page, many from 55 paginated CSMCRI "PhD awarded" pages, and IICT's staff lists
(which publish no e-mail at all; names link to "#"). CSMCRI's faculty list links every name to a profile
page that does carry the e-mail, but the 200-page budget ran out before those were reached. CCMB, where
profiles were reached, had e-mails for 44 of 97. Fixes: profile links from staff lists get top priority;
pages about clients, jobs, clubs, news, tenders etc. are never read as people; deep pagination is
deprioritised and "PhD awarded" lists are treated as historical; tables only read person-name columns;
LinkedIn and other off-site links are no longer stored as the profile; budget raised to 500 pages.

**Still to do:** a spot check of 30 random researchers against their source pages (name, designation,
department, email), and review of the 22 duplicate pairs. Accuracy will be recorded here.

Earlier manual checks (12 December 2026, by fetching homepages) already found that NCBS serves a
bot-protection page and Bose Institute's robots.txt could not be read. Both are paused in the seed data.

## 5. Bug found by the owner on 13 Dec: CSMCRI scientists' e-mail and phone not captured

- **What the owner saw:** CSMCRI scientists were listed, but without the e-mail and office phone that each scientist's own page shows (e.g. https://www.csmcri.res.in/node/3111).
- **Cause (checked on the real pages):** a scientist's page repeats the name four times (page title, heading, "Contact Details" box). The page classifier counted each repeat as a separate person, so the page looked like a staff list of four and the contact box was never read as one person's details.
- **Fix:** the classifier now counts distinct people, not mentions. The extractor version was raised to 5 so pages already downloaded are read again on the next run.
- **Verified:** a test built from the real structure of the CSMCRI team page and two profile pages (publications removed) now gives `smaiti@csmcri.res.in` / `6950 / 2567760` and `veeragurunathan@csmcri.res.in` / `241422`, one record per scientist. The same test failed before the fix.
