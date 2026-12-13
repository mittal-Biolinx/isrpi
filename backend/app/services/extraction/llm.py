"""LLM-based structured extraction (Claude). Optional: enabled when ANTHROPIC_API_KEY is set.

The model is instructed to copy facts verbatim from the page and return null
for anything absent. Output is validated, and every returned person must have
their name literally present in the page text, otherwise it is discarded
(anti-hallucination guard).
"""
from __future__ import annotations

import json
import logging
import re

from bs4 import BeautifulSoup

from ...config import settings
from ..text import _is_mobile, find_emails
from .heuristic import PersonCandidate

log = logging.getLogger(__name__)

SCHEMA = {
    "type": "object",
    "properties": {
        "page_type": {"type": "string", "enum": ["directory", "profile", "phd_list", "department", "laboratory", "historical", "other"]},
        "people": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "designation": {"type": ["string", "null"]},
                    "department": {"type": ["string", "null"]},
                    "email": {"type": ["string", "null"]},
                    "office_phone": {"type": ["string", "null"]},
                    "profile_url": {"type": ["string", "null"]},
                    "research_interests": {"type": ["string", "null"]},
                    "qualifications": {"type": "array", "items": {"type": "string"}},
                    "orcid": {"type": ["string", "null"]},
                    "supervisor_name": {"type": ["string", "null"]},
                    "topic": {"type": ["string", "null"]},
                    "registration_year": {"type": ["integer", "null"]},
                    "is_scholar": {"type": "boolean"},
                    "evidence_quote": {"type": "string"},
                },
                "required": ["name", "designation", "department", "email", "office_phone", "profile_url", "research_interests",
                             "qualifications", "orcid", "supervisor_name", "topic", "registration_year",
                             "is_scholar", "evidence_quote"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["page_type", "people"],
    "additionalProperties": False,
}

SYSTEM = (
    "You extract professional information about researchers from one web page of an Indian research "
    "institution. Copy facts exactly as written on the page. Use null for any field the page does not "
    "state; never infer or guess emails, designations, qualifications or years. Only include people "
    "who are listed as members of the institution (faculty, scientists, staff, scholars, fellows). "
    "Mark is_scholar true only when the page explicitly calls the person a PhD/research scholar, "
    "student, JRF or SRF. office_phone: the office or landline number shown for that person, copied exactly "
    "as written (even if it has no area code); null if none. Never return mobile, residence or fax numbers, "
    "and never home addresses. Write obfuscated e-mails such as name[at]inst[dot]res[dot]in in normal "
    "form (name@inst.res.in). evidence_quote is a "
    "short verbatim quote from the page that contains the person's name and designation."
)


def page_text(html: str, limit: int = 60000) -> str:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    # keep link targets so profile URLs can be copied
    for a in soup.find_all("a", href=True):
        if a["href"].startswith(("http", "/")):
            a.append(f" <{a['href']}>")
    txt = soup.get_text("\n", strip=True)
    return txt[:limit]


def extract_with_llm(html: str, page_url: str, client=None) -> tuple[str, list[PersonCandidate]] | None:
    if not settings.llm_enabled and client is None:
        return None
    try:
        import anthropic
    except ImportError:  # pragma: no cover
        return None
    client = client or anthropic.Anthropic()
    text = page_text(html)
    try:
        resp = client.beta.messages.create(
            model=settings.anthropic_model,
            max_tokens=16000,
            system=SYSTEM,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": f"Page URL: {page_url}\n\n<page>\n{text}\n</page>"}],
        )
    except Exception as e:  # network/API errors fall back to heuristics
        log.warning("LLM extraction failed for %s: %s", page_url, e)
        return None
    if resp.stop_reason in ("refusal", "max_tokens"):
        log.warning("LLM extraction stopped (%s) for %s", resp.stop_reason, page_url)
        return None
    raw = next((b.text for b in resp.content if b.type == "text"), "")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    norm_page = re.sub(r"\s+", " ", text).lower()
    page_emails = {e.lower() for e in find_emails(text)}
    page_digits = re.sub(r"\D", "", text)
    people = []
    for p in data.get("people", []):
        name = (p.get("name") or "").strip()
        if not name or name.lower() not in norm_page:
            continue  # hallucination guard: name must appear on the page
        email = (p.get("email") or "").strip().lower() or None
        if email and email not in page_emails:
            email = None  # must be on the page (plain or obfuscated)
        phone = p.get("office_phone")
        if phone:
            d = re.sub(r"\D", "", phone)
            phone = phone.strip() if d and d in page_digits and not _is_mobile(phone) else None
        people.append(PersonCandidate(
            name=name, designation=p.get("designation"), department=p.get("department"), email=email, phone=phone,
            profile_url=p.get("profile_url"), research_interests=p.get("research_interests"),
            qualifications=p.get("qualifications") or [], orcid=p.get("orcid"),
            supervisor_name=p.get("supervisor_name"), topic=p.get("topic"),
            registration_year=p.get("registration_year"), is_scholar=bool(p.get("is_scholar")),
            snippet=(p.get("evidence_quote") or "")[:800], method="llm"))
    return data.get("page_type", "other"), people
