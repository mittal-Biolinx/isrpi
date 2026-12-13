# Institution list in batches of 100

`ISRIP_batch_001.xlsx` ... `ISRIP_batch_038.xlsx` (100 institutions each) and `ISRIP_all_institutions.xlsx` (all 3,749).

- **Source:** OpenAlex institutions snapshot of 2026-10-14 (CC0), which includes ROR identifiers and official websites (ROR, CC0). The 100 hand-checked pilot institutes are marked "Already in app" and use their checked website.
- **Included:** Indian institutions of type education, research facility, government research body, non-profit, healthcare, other. Excluded: companies, funders, archives, ministries/state governments and similar non-research bodies.
- **Order:** 1 National labs and research institutes, 2 Institutes of National Importance (IIT, IISER, AIIMS, NIT, IISc...), 3 universities and medical institutes, 4 colleges, 5 institutions with under 20 publications in 2023-2025. Within each group, by number of publications in 2023-2025 (OpenAlex). Funding per institute is not openly published, so publications are the measure of research activity.
- **Websites were not opened one by one.** Some may be outdated; the person filling column M uses the current site.
- **Rebuild:** `python scripts/build_institution_master.py <institutions/*.gz>` (see the script header).
- **Departments:** column N names the department. Extra rows under an institute (only columns M and N filled) are its department pages. In the app, Crawler > Find department pages fills these in automatically.
- **Import:** in the app, Crawler > Import institution list. Links are added as crawl starting pages; nothing runs until someone presses Run.
