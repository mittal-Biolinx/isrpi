"""Build the master list of Indian research institutions, split into Excel files of 100 rows.

Source: the OpenAlex institutions snapshot (CC0), which carries ROR IDs and official websites from ROR (CC0).
Download it first (public, no login):
    see https://docs.openalex.org/download-all-data  ->  s3://openalex/data/jsonl/institutions/
Run:
    python scripts/build_institution_master.py /path/to/institutions/*.gz

Nothing here is invented: every row is an OpenAlex/ROR record (or one of our 100 checked pilot institutes).
Funding data is not openly available per institute, so "research activity" = publications 2023-2025 in OpenAlex.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "institution_batches"
YEARS = (2023, 2024, 2025)
SKIP_TYPES = {"company", "funder", "archive"}
NOT_RESEARCH = re.compile(r"^(government of|ministry of|department of (?!atomic|biotech|science|space)|"
                          r"office of|state of)|\b(police|high court|supreme court|election commission|"
                          r"reserve bank|parliament|municipal|indian (army|navy|air force|railways)$|government$|^world health organization|^united nations|development authority|forest department|public works|^bureau of indian standards|^institute of chartered|directorate of (?!.*research))", re.I)
INI = re.compile(r"indian institute of (technology|science|information technology|management)|"
                 r"indian institutes? of science education|national institute of technology|"
                 r"all india institute of medical sciences|\baiims\b|post ?graduate institute of medical|"
                 r"jawaharlal institute of postgraduate|national institute of pharmaceutical|"
                 r"indian statistical institute|homi bhabha national institute|academy of scientific and innovative|"
                 r"tata institute of fundamental|national institute of mental health", re.I)
GROUPS = {1: "1 - National lab / research institute", 2: "2 - Institute of National Importance (IIT, IISER, AIIMS, NIT...)",
          3: "3 - University / medical institute", 4: "4 - College",
          5: "5 - Few recent publications (under 20 in 2023-2025)"}
TYPE_LABEL = {"education": "Education", "facility": "Research facility", "government": "Government body",
              "nonprofit": "Non-profit", "healthcare": "Hospital / medical", "other": "Other"}

HEAD = ["Row ID", "Priority group", "Institution", "Type", "Parent body", "City", "State",
        "Official website (from ROR/OpenAlex)", "Publications 2023-2025", "ROR ID", "OpenAlex ID",
        "Already in app", "Researcher page URL(s) - FILL IN", "Department (optional)", "Your notes"]


def registrable(host: str) -> str:
    host = host.lower().split(":")[0].removeprefix("www.")
    p = host.split(".")
    if len(p) >= 3 and p[-1] == "in" and p[-2] in {"res", "ac", "gov", "nic", "org", "edu", "co", "ernet"}:
        return ".".join(p[-3:])
    return ".".join(p[-2:])


def norm(name: str) -> str:
    return re.sub(r"[^a-z ]", " ", re.sub(r"^(csir|icar|icmr|drdo|dbt)[- ]", "", name.lower())).strip()


def recent(r) -> int:
    return sum(c.get("works_count", 0) for c in r.get("counts_by_year") or [] if c.get("year") in YEARS)


def group(r, n) -> int:
    name, t = r["display_name"], r["type"]
    if n < 20:
        return 5
    if INI.search(name):
        return 2
    if re.search(r"\bcollege\b", name, re.I) and not re.search(r"\buniversity\b", name, re.I):
        return 4
    if t in {"facility", "government", "nonprofit", "other"}:
        return 1
    return 3


def main(paths: list[str]):
    rows = []
    for p in paths:
        with gzip.open(p, "rt") as f:
            for line in f:
                r = json.loads(line)
                if r.get("country_code") == "IN" and r.get("type") not in SKIP_TYPES and r.get("homepage_url") \
                        and not NOT_RESEARCH.search(r["display_name"]):
                    rows.append(r)
    pilots = json.loads((ROOT / "data" / "seed" / "pilot_institutions.json").read_text())
    # Pair each checked pilot with its best OpenAlex record: same website domain AND similar name, or a near-
    # identical name. Highest-scoring pairs first, one record per pilot (sub-units share the parent's domain).
    pairs = []
    for p in pilots:
        pd = registrable(urlsplit(p["website"]).netloc)
        for i, r in enumerate(rows):
            sc = fuzz.ratio(norm(p["name"]), norm(r["display_name"]))
            same = registrable(urlsplit(r["homepage_url"]).netloc) == pd
            if (same and sc >= 55) or sc >= 93:
                pairs.append((sc + (25 if same else 0), p["rank"], i))
    match, taken = {}, set()
    for sc, rank, i in sorted(pairs, reverse=True):
        if rank not in taken and i not in match:
            match[i] = next(p for p in pilots if p["rank"] == rank)
            taken.add(rank)
    out = []
    for i, r in enumerate(rows):
        n = recent(r)
        pil = match.get(i)
        parents = [a["display_name"] for a in r.get("associated_institutions") or [] if a.get("relationship") == "parent"]
        g = group(r, n)
        if pil and g == 5:
            g = 1
        out.append(dict(group=g, name=r["display_name"], type=TYPE_LABEL.get(r["type"], r["type"]),
                        parent="; ".join(parents[:2]), city=(r.get("geo") or {}).get("city") or "",
                        state=(r.get("geo") or {}).get("region") or "",
                        website=pil["website"] if pil else r["homepage_url"], pubs=n,
                        ror=(r.get("ror") or "").replace("https://ror.org/", ""),
                        oa=r["id"].replace("https://openalex.org/", ""),
                        pilot=f"Yes - pilot #{pil['rank']}" if pil else "", page=pil.get("people_page", "") if pil else ""))
    for p in pilots:  # checked pilot institutes that OpenAlex does not list separately
        if p["rank"] not in taken:
            out.append(dict(group=1, name=p["name"], type=p["category"], parent=p["parent"], city=p["city"],
                            state=p["state"], website=p["website"], pubs=None, ror="", oa="",
                            pilot=f"Yes - pilot #{p['rank']}", page=p.get("people_page", "")))
    out.sort(key=lambda x: (x["group"], -(x["pubs"] or 0), x["name"]))
    for i, x in enumerate(out, 1):
        x["rid"] = f"IN-{i:04d}"
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.xlsx"):
        old.unlink()
    for b in range(0, len(out), 100):
        write_xlsx(OUT / f"ISRIP_batch_{b // 100 + 1:03d}.xlsx", out[b:b + 100], b // 100 + 1, len(out))
    write_xlsx(OUT / "ISRIP_all_institutions.xlsx", out, 0, len(out))
    from collections import Counter
    print(len(out), "institutions;", (len(out) + 99) // 100, "batches;", dict(sorted(Counter(x["group"] for x in out).items())))


def write_xlsx(path: Path, rows: list[dict], batch: int, total: int):
    wb = Workbook()
    ws = wb.active
    ws.title = "Institutions"
    ws.append(HEAD)
    for x in rows:
        ws.append([x["rid"], GROUPS[x["group"]], x["name"], x["type"], x["parent"], x["city"], x["state"], x["website"],
                   x["pubs"], x["ror"], x["oa"], x["pilot"], x["page"], "", ""])
    bold, fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E79")
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for c in ws[1]:
        c.font, c.fill = bold, fill
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for row in ws.iter_rows(min_row=2, min_col=13, max_col=14):  # link + department
        for c in row:
            c.fill = yellow
    for col, w in zip("ABCDEFGHIJKLMNO", [9, 30, 45, 16, 28, 14, 16, 38, 12, 12, 13, 15, 55, 24, 30]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = ws.dimensions
    dv = DataValidation(type="custom", formula1='OR(M2="",LEFT(M2,4)="http")', allow_blank=True,
                        error="Paste a full link starting with http:// or https://", showErrorMessage=True)
    ws.add_data_validation(dv)
    dv.add(f"M2:M{len(rows) + 1}")
    h = wb.create_sheet("How to fill")
    for line in [
        f"ISRIP institution list - {'batch ' + str(batch) if batch else 'all batches'} ({len(rows)} of {total} institutions)",
        "",
        "1. Open each institution's website (column H). If the link is old, use the institute's current site.",
        "2. Find the page that lists its scientists / faculty (or a page that links to each person's profile).",
        "3. Copy that page's link from the browser address bar into column M (yellow).",
        "",
        "INSTITUTES WITH SEVERAL DEPARTMENTS (each with its own people page) - either way works:",
        "   a) Insert a new row under the institute for each department (right-click the row number > Insert).",
        "      In the new row fill only column M (the link) and column N (the department name).",
        "      Leave the other columns of that row empty: the app knows it belongs to the institute above.",
        "   b) Or put all links in the one cell, each on its own line (Alt+Enter on Windows, Option+Enter on Mac),",
        "      writing the department first if you like:  Chemistry: https://...",
        "   The department name is optional; it is saved with each researcher found on that page.",
        "",
        "4. Leave column M empty if you can't find such a page. Use column O for any note.",
        "5. Don't change columns A, J or K: the app uses them to recognise the institution.",
        "6. Save the file and upload it in the app: Crawler > Import institution list.",
        "",
        "Order: national labs and research institutes first, then institutes of national importance (IIT, IISER, AIIMS...),",
        "universities, colleges, and institutions with few recent publications last.",
        "Within each group, institutions with more publications in 2023-2025 come first.",
        "Funding figures are not published in open data, so research output is used as the measure.",
        "",
        "Source: OpenAlex institutions data (CC0), with ROR identifiers and websites (CC0). Websites were not",
        "checked one by one; some may be out of date. Rows marked 'Already in app' are our 100 checked pilots.",
    ]:
        h.append([line])
    h.column_dimensions["A"].width = 110
    h["A1"].font = Font(bold=True, size=13)
    wb.save(path)


if __name__ == "__main__":
    main(sys.argv[1:])
