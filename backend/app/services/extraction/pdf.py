"""PDF text extraction (pdfminer). OCR is intentionally not run automatically:
scanned PDFs are flagged for manual review instead."""
from __future__ import annotations

import io
import html as _html

from pdfminer.high_level import extract_text


def pdf_to_text(data: bytes, max_pages: int = 40) -> str:
    try:
        return extract_text(io.BytesIO(data), maxpages=max_pages) or ""
    except Exception:
        return ""


def pdf_to_pseudo_html(text: str) -> str:
    """Wrap PDF lines as paragraphs so the HTML extractors can run on them."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return "<html><body>" + "".join(f"<p>{_html.escape(ln)}</p>" for ln in lines) + "</body></html>"
