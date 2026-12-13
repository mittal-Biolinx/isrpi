"""Rule-based extraction of researcher candidates from HTML.

Produces ``PersonCandidate`` objects. Missing fields are None - never guessed.
Every candidate keeps the exact text snippet it came from as evidence.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup, NavigableString, Tag

from ..crawler.discovery import registrable
from ..text import (DESIGNATION_HINT, find_phones, ORCID_RE, clean_name, extract_qualifications, find_emails, normalise_designation,
                    orcid_checksum_ok)

NAME_STOP = {
    "department", "institute", "research", "contact", "home", "university", "laboratory", "centre", "center",
    "science", "sciences", "office", "faculty", "division", "school", "about", "us", "the", "of", "and", "for",
    "india", "national", "council", "programme", "program", "group", "page", "news", "events", "staff", "members",
    "scientists", "people", "directory", "list", "click", "here", "more", "read", "view", "profile", "email",
    "phone", "tel", "fax", "biology", "chemistry", "technology", "engineering", "lab", "admin", "administration",
    "government", "ministry", "board", "committee", "head", "dean", "director", "professor", "scientist",
    "associate", "assistant", "senior", "junior", "principal", "chief", "emeritus", "visiting", "adjunct",
    "interests", "area", "areas", "publications", "biotechnology", "medical", "academic", "academics",
}
HONORIFIC_NAME_RE = re.compile(r"\b(?:Dr|Prof|Professor|Mr|Ms|Mrs|Shri|Smt)\.?(?:\s*\((?:Mrs?|Ms|Smt|Shri|Kum)\.?\))?\s+((?:[A-Z][A-Za-z'\-]*\.?\s*){1,5})")
INTEREST_LABEL_RE = re.compile(
    r"(research\s+(?:interests?|areas?|focus|topics?)|areas?\s+of\s+(?:research|interest|specialisation|specialization|expertise)|"
    r"speciali[sz]ation|expertise|research\s+summary)\s*[:\-–]?\s*", re.I)
DEPT_RE = re.compile(r"((?:Department|Dept\.?|Division|Centre|Center|School|Laboratory|Unit)\s+(?:of|for)\s+[A-Z][\w&,\- ]{2,80})")
SUPERVISOR_RE = re.compile(r"(?:supervisor|guide|mentor|advisor|adviser)\s*[:\-–]\s*((?:Dr\.?|Prof\.?)?\s*[A-Z][\w.' \-]{2,60})", re.I)
TOPIC_RE = re.compile(r"(?:research\s+topic|thesis(?:\s+title)?|topic|working\s+on|project\s+title)\s*[:\-–]\s*([^\n|;]{6,300})", re.I)
YEAR_RE = re.compile(r"(?:registration|joined|joining|admitted|enrol(?:l)?ed|batch)\D{0,20}((?:19|20)\d{2})", re.I)


@dataclass
class PersonCandidate:
    name: str
    honorific: str = ""
    designation: str | None = None
    department: str | None = None
    email: str | None = None
    phone: str | None = None
    profile_url: str | None = None
    research_interests: str | None = None
    qualifications: list[str] = field(default_factory=list)
    orcid: str | None = None
    scholar_url: str | None = None
    supervisor_name: str | None = None
    topic: str | None = None
    registration_year: int | None = None
    is_scholar: bool = False
    snippet: str = ""
    method: str = "heuristic"

    def to_dict(self):
        return asdict(self)


def looks_like_name(s: str) -> bool:
    s = s.strip()
    if not (4 <= len(s) <= 60) or any(ch.isdigit() for ch in s) or "@" in s:
        return False
    tokens = [t for t in re.split(r"\s+", s) if t]
    if not (2 <= len(tokens) <= 6):
        return False
    caps = 0
    for t in tokens:
        tt = t.strip(".,")
        if tt.lower() in NAME_STOP:
            return False
        if re.fullmatch(r"[A-Z]\.?", tt) or re.fullmatch(r"[A-Z][a-zA-Z'\-]+", tt) or re.fullmatch(r"(?:[A-Z]\.){1,3}[A-Z]?[a-z]*", tt):
            caps += 1
        else:
            return False
    return caps == len(tokens)


def _text(el) -> str:
    return " ".join(el.get_text(" ", strip=True).split()) if el is not None else ""


def _lines(el: Tag) -> list[str]:
    raw = el.get_text("\n", strip=True)
    return [" ".join(x.split()) for x in raw.split("\n") if x.strip()]


def _designation_from_lines(lines: list[str], name: str) -> str | None:
    for ln in lines:
        if name and name in ln and len(ln) - len(name) < 6:
            continue
        cand = re.sub(re.escape(name), "", ln) if name else ln
        cand = re.sub(r"^\s*(?:Dr|Prof|Professor|Mr|Ms|Mrs)\.?\s*[,]?\s*", "", cand)
        cand = re.sub(r"\b(?:Ph\.?\s?D|M\.?Sc|M\.?Tech|MBBS|MD)\b\.?", "", cand).strip(" ,;:-|")
        if 3 <= len(cand) <= 120 and DESIGNATION_HINT.search(cand) and "@" not in cand:
            return normalise_designation(cand)
    return None


def _dept_from_lines(lines: list[str]) -> str | None:
    for ln in lines:
        m = DEPT_RE.search(ln)
        if m:
            return re.split(r"\s+(?:Email|E-mail|Phone|Tel|Research)\b", m.group(1).strip())[0].strip(" ,;")
    return None


def _interests_from_text(text: str) -> str | None:
    m = INTEREST_LABEL_RE.search(text)
    if not m:
        return None
    tail = text[m.end():].strip()
    tail = re.split(r"\b(?:Publications?|Selected publications|Contact|Email|E-mail|Phone|Education|Awards?|Honou?rs?|Patents?)\b\s*[:\-]?", tail)[0]
    tail = tail.strip(" :-–")
    return tail[:1500] or None


def _contact_phones(lines: list[str]) -> list[str]:
    """Labelled office numbers anywhere; unlabelled numbers only on the 3 lines after an e-mail line."""
    out = find_phones("", lines)
    for i, ln in enumerate(lines):
        if find_emails(ln) or "[at]" in ln.lower() or "(at)" in ln.lower():
            for p in find_phones("", lines[i + 1:i + 4], near_email=True) + find_phones("", [re.sub(r"\S+@\S+", " ", ln)], near_email=True):
                if p not in out:
                    out.append(p)
    return out


def _ids(block: Tag, text: str, base_url: str) -> tuple[str | None, str | None]:
    orcid = None
    for m in ORCID_RE.findall(text + " " + " ".join(a.get("href", "") for a in block.find_all("a", href=True))):
        if orcid_checksum_ok(m):
            orcid = m
            break
    scholar = None
    for a in block.find_all("a", href=True):
        if "scholar.google" in a["href"]:
            scholar = urljoin(base_url, a["href"])
            break
    return orcid, scholar


def _profile_link(block: Tag, name: str, base_url: str) -> str | None:
    best = None
    site = registrable(urlsplit(base_url).netloc)
    for a in block.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("mailto:", "tel:", "#", "javascript:")) or "scholar.google" in href or "orcid.org" in href:
            continue
        if re.match(r"^(www\.)?[a-z0-9\-]+\.(com|in|org|net)/", href, re.I):
            href = "https://" + href  # "www.linkedin.com/..." written without a scheme
        full = urljoin(base_url, href)
        if registrable(urlsplit(full).netloc) != site:
            continue  # LinkedIn, ResearchGate etc. are not the official profile
        t = _text(a).lower()
        last = name.split()[-1].lower() if name else ""
        if (last and last in t) or re.search(r"profile|more|details|read more|view|biodata|cv|home ?page", t):
            return urljoin(base_url, href)
        best = best or urljoin(base_url, href)
    return None if best is None else (best if len(block.find_all("a", href=True)) == 1 else None)


def _name_nodes(soup: BeautifulSoup) -> list[tuple[Tag, str, str]]:
    """Find elements that carry a person's name. Returns (element, name, honorific)."""
    found, seen_names = [], set()
    for el in soup.find_all(["h2", "h3", "h4", "h5", "strong", "b", "a", "td", "span", "p", "div", "li", "dt"]):
        own = " ".join(s.strip() for s in el.find_all(string=True, recursive=False) if isinstance(s, NavigableString)).strip()
        txt = own if own else (_text(el) if len(el.find_all(True)) <= 2 else "")
        if not txt or len(txt) > 90:
            continue
        m = HONORIFIC_NAME_RE.search(txt)
        if m:
            raw = txt[m.start():]
        elif el.name in ("h2", "h3", "h4", "h5", "strong", "b", "a", "dt") and looks_like_name(txt):
            raw = txt
        else:
            continue
        raw = re.sub(r"^(Dr|Prof)\.?\s*\((?:Mrs?|Ms|Smt|Shri|Kum)\.?\)\s*", r"\1. ", raw, flags=re.I)  # "Dr.(Ms.) Name"
        raw = re.split(r"\s[,|–\-]\s|,|\(|\|", raw)[0]
        name, hon = clean_name(raw)
        if not looks_like_name(name):
            continue
        key = (name, id(el.parent))
        if key in seen_names:
            continue
        seen_names.add(key)
        found.append((el, name, hon))
    # drop nodes nested inside another node carrying the same name
    result = []
    for el, name, hon in found:
        if any(o is not el and n == name and el in o.descendants for o, n, _ in found):
            continue
        result.append((el, name, hon))
    return result


def _block_for(el: Tag, name: str, all_names: set[str]) -> Tag:
    block = el
    cur = el
    for _ in range(6):
        parent = cur.parent
        if parent is None or parent.name in ("body", "html", "[document]"):
            break
        ptext = _text(parent)
        others = [n for n in all_names if n != name and n in ptext]
        if others or len(ptext) > 2500:
            break
        block = parent
        cur = parent
    return block


# ---------------------------------------------------------------- tables
_COL_SUP = re.compile(r"supervisor|guide|mentor|advis|affiliation|research group|group leader|\bpi\b|faculty in charge", re.I)
_COL_NAME = re.compile(r"\bname\b", re.I)
_COL_NOT_PERSON = re.compile(r"client|company|firm|organi[sz]ation|party|licensee|industry|agency|institut|technolog|"
                             r"project|product|course|programme|program|event|title|scheme|vendor|item", re.I)
_COL_DESIG = re.compile(r"designation|position|status|category|post\b|title of post", re.I)
_COL_TOPIC = re.compile(r"topic|thesis|research (?:area|title|interest)|project", re.I)
_COL_DEPT = re.compile(r"department|division|school|centre|unit|lab", re.I)
_COL_EMAIL = re.compile(r"e-?mail", re.I)
_COL_PHONE = re.compile(r"phone|tel|landline|ext|contact", re.I)


def _cells(tr: Tag) -> list[Tag]:
    return tr.find_all(["td", "th"], recursive=False)


def _table_columns(header: list[str]) -> dict[str, int]:
    cols: dict[str, int] = {}
    for i, h in enumerate(header):
        if _COL_SUP.search(h):
            cols.setdefault("supervisor", i)
        elif _COL_NAME.search(h) and not _COL_NOT_PERSON.search(h):
            cols.setdefault("name", i)
        elif _COL_EMAIL.search(h):
            cols.setdefault("email", i)
        elif _COL_PHONE.search(h):
            cols.setdefault("phone", i)
        elif _COL_DESIG.search(h):
            cols.setdefault("designation", i)
        elif _COL_TOPIC.search(h):
            cols.setdefault("topic", i)
        elif _COL_DEPT.search(h):
            cols.setdefault("department", i)
    return cols


def _extract_tables(soup: BeautifulSoup, page_url: str, page_type: str) -> tuple[list[PersonCandidate], list[Tag]]:
    """Read tables that have a header row with a Name column, one person per row.
    Names in supervisor / group columns are recorded as the supervisor, never as extra people."""
    out, used = [], []
    for table in soup.find_all("table"):
        rows = [tr for tr in table.find_all("tr") if not tr.find("table")]
        if len(rows) < 3:
            continue
        hdr_i = next((i for i, tr in enumerate(rows[:3]) if any(_COL_NAME.search(_text(c)) for c in _cells(tr))), None)
        if hdr_i is None:
            continue
        cols = _table_columns([_text(c) for c in _cells(rows[hdr_i])])
        if "name" not in cols:
            continue
        found = []
        for tr in rows[hdr_i + 1:]:
            cells = _cells(tr)
            get = lambda k: _text(cells[cols[k]]) if k in cols and cols[k] < len(cells) else ""  # noqa: E731
            name, hon = clean_name(get("name"))
            if not looks_like_name(name):
                continue
            row_text = " | ".join(_text(c) for c in cells)
            # cells other than the mapped columns may hold labelled details ("Supervisor: ...; Topic: ...")
            extra = [x.strip() for i, c in enumerate(cells) if i not in cols.values()
                     for x in re.split(r";|\n", _text(c)) if x.strip()]
            desig = normalise_designation(get("designation")) if get("designation") else (next((normalise_designation(x) for x in extra if DESIGNATION_HINT.search(x) and len(x) < 80), None)
                                   or _designation_from_lines(extra, name))
            sup_m = SUPERVISOR_RE.search(row_text)
            sup = clean_name(get("supervisor"))[0] if get("supervisor") else (clean_name(sup_m.group(1))[0] if sup_m else None)
            topic_m, year_m = TOPIC_RE.search(row_text), YEAR_RE.search(row_text)
            emails = find_emails(get("email") or row_text)
            phones = (find_phones("", [get("phone")], near_email=True) if get("phone") else find_phones(row_text))
            is_sch = bool(desig and re.search(r"scholar|student|JRF|SRF|ph\.?d|fellow", desig, re.I)
                          and not re.search(r"post", desig, re.I)) or (page_type == "phd_list" and not desig)
            found.append(PersonCandidate(
                name=name, honorific=hon, designation=desig, department=get("department") or _dept_from_lines(extra),
                email=emails[0] if emails else None, phone=phones[0] if phones else None,
                profile_url=_profile_link(cells[cols["name"]], name, page_url),
                qualifications=extract_qualifications(get("name")),
                supervisor_name=sup if sup and looks_like_name(sup) else None,
                topic=get("topic") or (topic_m.group(1).strip() if topic_m else None),
                registration_year=int(year_m.group(1)) if year_m else None,
                research_interests=_interests_from_text(row_text),
                is_scholar=is_sch, snippet=row_text[:800]))
        if len(found) >= 2:
            out += found
            used.append(table)
    return out, used


def extract_people(html: str, page_url: str, page_type: str = "directory") -> list[PersonCandidate]:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        t.decompose()
    if page_type == "profile":
        return [c for c in [extract_profile(soup, page_url)] if c]
    table_people, used = _extract_tables(soup, page_url, page_type)
    for t in used:
        t.decompose()
    nodes = _name_nodes(soup)
    all_names = {n for _, n, _ in nodes}
    out, seen = list(table_people), {c.name for c in table_people}
    scholar_page = page_type == "phd_list"
    for el, name, hon in nodes:
        if name in seen:
            continue
        block = _block_for(el, name, all_names)
        lines = _lines(block)
        if len(lines) <= 1:  # flat layout (e.g. PDF text, <p> lists): read following siblings
            sib = block.find_next_sibling()
            for _ in range(8):
                if sib is None:
                    break
                st = _text(sib)
                if any(n != name and n in st for n in all_names):
                    break
                lines.append(st)
                sib = sib.find_next_sibling()
        text = " ".join(lines)
        designation = _designation_from_lines(lines, name)
        # a directory entry needs some professional signal besides the name
        emails = find_emails(text + " " + " ".join(a["href"][7:] for a in block.find_all("a", href=True) if a["href"].startswith("mailto:")))
        if not (designation or hon or emails or scholar_page):
            continue
        seen.add(name)
        orcid, scholar = _ids(block, text, page_url)
        dept = _dept_from_lines(lines)
        phones = _contact_phones(lines)
        sup = SUPERVISOR_RE.search(text)
        topic = TOPIC_RE.search(text)
        year = YEAR_RE.search(text)
        is_sch = scholar_page or bool(designation and re.search(r"scholar|student|JRF|SRF|fellow", designation, re.I) and not re.search(r"post", designation, re.I))
        out.append(PersonCandidate(
            name=name, honorific=hon, designation=designation, department=dept,
            email=emails[0] if emails else None, phone=phones[0] if phones else None,
            profile_url=_profile_link(block, name, page_url),
            research_interests=_interests_from_text(text), qualifications=extract_qualifications(text),
            orcid=orcid, scholar_url=scholar,
            supervisor_name=clean_name(sup.group(1))[0] if sup else None,
            topic=topic.group(1).strip() if topic else None,
            registration_year=int(year.group(1)) if year else None,
            is_scholar=is_sch, snippet=text[:800]))
    return out


def extract_profile(soup: BeautifulSoup, page_url: str) -> PersonCandidate | None:
    name, hon = None, ""
    for el in soup.find_all(["h1", "h2", "h3", "h4"])[:12]:
        t = _text(el)
        m = HONORIFIC_NAME_RE.search(t)
        raw = t[m.start():] if m else t
        raw = re.split(r",|\(|\|", raw)[0]
        n, h = clean_name(raw)
        if looks_like_name(n):
            name, hon = n, h
            break
    if not name and soup.title:
        n, h = clean_name(re.split(r"[|\-–:]", _text(soup.title))[0])
        if looks_like_name(n):
            name, hon = n, h
    if not name:
        return None
    body = soup.body or soup
    lines = _lines(body)
    text = " ".join(lines)
    designation = _designation_from_lines(lines[:40], name)
    emails = find_emails(text + " " + " ".join(a["href"][7:] for a in body.find_all("a", href=True) if a["href"].startswith("mailto:")))
    orcid, scholar = _ids(body, text, page_url)
    dept = _dept_from_lines(lines[:40])
    phones = _contact_phones(lines[:200])
    interests = None
    for hdr in body.find_all(["h2", "h3", "h4", "strong", "b", "dt"]):
        if INTEREST_LABEL_RE.fullmatch(_text(hdr).rstrip(":").strip() + " ") or INTEREST_LABEL_RE.match(_text(hdr)):
            parts = []
            for sib in hdr.find_all_next(string=False, limit=12):
                if sib.name in ("h1", "h2", "h3", "h4") and sib is not hdr:
                    break
                if sib.name in ("p", "li", "dd", "div", "span") and _text(sib):
                    parts.append(_text(sib))
                if sum(len(p) for p in parts) > 1200:
                    break
            interests = " ".join(dict.fromkeys(parts))[:1500] or None
            break
    if not interests:
        interests = _interests_from_text(text)
    return PersonCandidate(
        name=name, honorific=hon, designation=designation, department=dept,
        email=emails[0] if emails else None, phone=phones[0] if phones else None,
        profile_url=page_url, research_interests=interests,
        qualifications=extract_qualifications(text[:4000]), orcid=orcid, scholar_url=scholar,
        is_scholar=bool(designation and re.search(r"scholar|student|JRF|SRF", designation, re.I)),
        snippet=text[:800])
