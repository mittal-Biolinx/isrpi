"""Excel / CSV exports with source attribution."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from ..models import Researcher

COLUMNS = ["ISRIP ID", "Name", "Designation", "Role category", "Institution", "Department", "City", "State",
           "Research interests", "Specialisations", "Highest qualification", "ORCID", "Official email", "Office phone (as published)",
           "Profile URL", "Verification", "Record status", "Confidence", "Last verified", "Source URL",
           "Extraction method"]
ATTRIBUTION = ("Source: ISRIP (India Scientific Research Intelligence Platform). Each row cites the public page it was "
               "collected from. Verification: A = officially verified, B = extracted from an identifiable public "
               "source, not independently verified, C = historical or needs review. Generated {ts}.")


def researcher_row(r: Researcher) -> list:
    cur = next((a for a in r.affiliations if a.is_current), r.affiliations[0] if r.affiliations else None)
    ev = r.primary_evidence
    return [r.id, r.full_name, cur.designation if cur else None, cur.role_category if cur else None,
            cur.institution.name if cur else None, cur.unit.name if cur and cur.unit else None,
            cur.institution.city if cur else None, cur.institution.state if cur else None,
            r.research_interests, "; ".join(sorted({s.node.name for s in r.specialisations})), r.highest_qualification,
            r.orcid, r.official_email, r.official_phone, r.profile_url, r.verification, r.record_status, r.confidence,
            r.last_verified_at.date().isoformat() if r.last_verified_at else None,
            ev.url if ev else None, ev.extraction_method if ev else None]


def to_xlsx(rows: list[list], columns: list[str] = COLUMNS, title: str = "Researchers") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws.append(columns)
    for c in ws[1]:
        c.font = Font(bold=True)
    for row in rows:
        ws.append(["" if v is None else v for v in row])
    for i, col in enumerate(columns, 1):
        ws.column_dimensions[get_column_letter(i)].width = min(60, max(12, len(col) + 2))
    ws.freeze_panes = "A2"
    meta = wb.create_sheet("About this export")
    meta.append([ATTRIBUTION.format(ts=datetime.now(timezone.utc).isoformat(timespec="seconds"))])
    meta.append(["Rows", len(rows)])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_csv(rows: list[list], columns: list[str] = COLUMNS) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["# " + ATTRIBUTION.format(ts=datetime.now(timezone.utc).isoformat(timespec="seconds"))])
    w.writerow(columns)
    for row in rows:
        w.writerow(["" if v is None else v for v in row])
    return buf.getvalue().encode("utf-8")
