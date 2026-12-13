"""Link discovery and page classification (heuristic layer; an LLM classifier can override)."""
from __future__ import annotations

import gzip
import re
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup

from ..text import DESIGNATION_HINT, find_emails

PEOPLE_TERMS = {
    "faculty": 5, "faculties": 3, "scientist": 5, "scientists": 6, "people": 5, "researchers": 5, "research staff": 5,
    "our team": 4, "team": 3, "staff": 3, "directory": 3, "principal investigator": 5, "investigators": 4, "pi": 1,
    "research scholar": 6, "scholars": 5, "phd": 5, "ph.d": 5, "doctoral": 5, "students": 3,
    "research associate": 4, "postdoc": 4, "post-doc": 4, "fellows": 3, "members": 3, "group leaders": 5,
    "profile": 3, "profiles": 4, "who's who": 4, "expertise": 2, "biodata": 3, "cv": 1,
}
STRUCTURE_TERMS = {
    "department": 3, "departments": 4, "division": 3, "divisions": 3, "centre": 2, "center": 2, "school": 2,
    "laboratory": 3, "laboratories": 4, "labs": 3, "lab": 2, "research group": 4, "research groups": 4,
    "research areas": 3, "research": 1, "academics": 2, "units": 2, "facilities": 1,
}
NEGATIVE_TERMS = {
    "tender": -8, "tenders": -8, "recruitment": -5, "vacancy": -6, "vacancies": -6, "advertisement": -5,
    "admission": -3, "news": -4, "events": -4, "event": -3, "gallery": -6, "photo": -5, "video": -5,
    "rti": -6, "login": -10, "logout": -10, "signin": -10, "register": -6, "careers": -4, "notice": -3,
    "circular": -4, "hindi": -2, "sitemap": 0, "feedback": -5, "contact": -1, "press": -4, "annual report": -1,
    "calendar": -5, "holiday": -6, "canteen": -6, "purchase": -6, "procurement": -6, "e-office": -8, "webmail": -10,
    "client": -8, "clients": -8, "customer": -8, "customers": -8, "licensee": -8, "licensees": -8, "mou": -6,
    "mous": -6, "business": -4, "club": -8, "staffclub": -8, "job": -6, "jobs": -6, "notification": -5,
    "notifications": -5, "awarded": -3, "sports": -6, "swachh": -6, "tour": -5,
}
HISTORICAL_TERMS = ["former", "retired", "alumni", "emeriti", "past members", "superannuated", "deceased", "obituary",
                    "awarded", "passed out"]
# Pages that list companies, jobs, clubs, news etc.: never read as people even if they contain names.
NOT_PEOPLE_RE = re.compile(r"client|customer|licens|\bmous?\b|tender|recruit|vacanc|job|notification|club|news|event|"
                           r"gallery|press|circular|purchase|procurement|award(?!ed)", re.I)
SKIP_EXT = re.compile(r"\.(jpg|jpeg|png|gif|svg|webp|ico|css|js|zip|rar|gz|mp4|mp3|avi|mov|doc|docx|xls|xlsx|ppt|pptx|exe|apk|dmg)(\?|$)", re.I)


def registrable(host: str) -> str:
    host = host.lower().split(":")[0].removeprefix("www.")
    parts = host.split(".")
    # crude handling of Indian second-level domains: res.in, ac.in, gov.in, nic.in, org.in, edu.in, co.in
    if len(parts) >= 3 and parts[-1] == "in" and parts[-2] in {"res", "ac", "gov", "nic", "org", "edu", "co", "ernet"}:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def same_site(url: str, base_url: str) -> bool:
    return registrable(urlsplit(url).netloc) == registrable(urlsplit(base_url).netloc)


def normalise_url(href: str, base: str) -> str | None:
    if not href:
        return None
    href = href.strip()
    if href.startswith(("mailto:", "tel:", "javascript:", "#", "data:")):
        return None
    u, _ = urldefrag(urljoin(base, href))
    p = urlsplit(u)
    if p.scheme not in ("http", "https"):
        return None
    if SKIP_EXT.search(p.path):
        return None
    return u


def _score_text(text: str, table: dict[str, int]) -> int:
    t = " " + re.sub(r"[^a-z0-9.' ]+", " ", text.lower()) + " "
    return sum(w for k, w in table.items() if f" {k} " in t)


def score_link(anchor: str, url: str) -> float:
    path = urlsplit(url).path.replace("/", " ").replace("-", " ").replace("_", " ")
    s = 0.0
    for tbl in (PEOPLE_TERMS, STRUCTURE_TERMS, NEGATIVE_TERMS):
        s += _score_text(anchor, tbl) * 1.0 + _score_text(path, tbl) * 0.6
    if url.lower().endswith(".pdf"):
        s += 1 if _score_text(anchor + " " + path, PEOPLE_TERMS) > 0 else -4
    # deep pagination (?page=40) eats the page budget: allow the first few pages only
    m = re.search(r"[?&](?:page|pg|p|start|offset)=(\d+)", url, re.I)
    if m and int(m.group(1)) > 2:
        s -= min(8.0, 1.0 + int(m.group(1)) * 0.5)
    return s


@dataclass
class Link:
    url: str
    anchor: str
    score: float


def extract_links(html: str, base_url: str, site_url: str) -> list[Link]:
    soup = BeautifulSoup(html, "lxml")
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        u = normalise_url(a["href"], base_url)
        if not u or u in seen or not same_site(u, site_url):
            continue
        seen.add(u)
        anchor = " ".join(a.get_text(" ", strip=True).split())[:200] or (a.get("title") or "")
        out.append(Link(u, anchor, score_link(anchor, u)))
    return out


def parse_sitemap(xml_bytes: bytes) -> tuple[list[str], list[str]]:
    """Returns (page_urls, child_sitemaps)."""
    if xml_bytes[:2] == b"\x1f\x8b":
        xml_bytes = gzip.decompress(xml_bytes)
    soup = BeautifulSoup(xml_bytes, "xml")
    pages = [loc.get_text(strip=True) for u in soup.find_all("url") for loc in u.find_all("loc")[:1]]
    children = [loc.get_text(strip=True) for s in soup.find_all("sitemap") for loc in s.find_all("loc")[:1]]
    return pages, children


@dataclass
class PageClass:
    page_type: str  # directory|profile|department|laboratory|phd_list|historical|pdf|other
    score: float
    signals: dict


def classify_page(html: str, url: str) -> PageClass:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    title = (soup.title.get_text(" ", strip=True) if soup.title else "")
    h = " ".join(x.get_text(" ", strip=True) for x in soup.find_all(["h1", "h2"])[:6])
    text = soup.get_text(" ", strip=True)
    low_head = (title + " " + h + " " + urlsplit(url).path).lower()
    designations = len(DESIGNATION_HINT.findall(text))
    # Count distinct people, not mentions: a profile page repeats its one name in the
    # title, heading and contact box, which must not make it look like a staff list.
    hon_names = {" ".join(m.group(2).replace(".", " ").lower().split()[:2])
                 for m in re.finditer(r"\b(Dr\.?|Prof\.?|Professor)\s*(?:\((?:Ms|Mrs|Mr|Smt|Shri)\.?\)\s*)?"
                                      r"([A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3})", text)}
    honorifics = len(hon_names)
    emails = len(find_emails(text))
    interests = bool(re.search(r"research (interests?|areas?|focus)|area of (research|specialisation|specialization|expertise)", text, re.I))
    phd = bool(re.search(r"(ph\.?\s?d\.?|research|doctoral) (scholars?|students?)|\bJRF\b|\bSRF\b", low_head + " " + text[:3000], re.I))
    hist = any(t in low_head for t in HISTORICAL_TERMS)
    signals = dict(title=title[:200], designations=designations, honorifics=honorifics, emails=emails,
                   interests=interests, phd=phd, historical=hist, text_len=len(text))
    if hist:
        return PageClass("historical", 2.0, signals)
    people_count = max(honorifics, min(designations, emails + honorifics + 1))
    if phd and people_count >= 3 and re.search(r"scholar|student|jrf|srf|phd|ph\.d", low_head, re.I):
        return PageClass("phd_list", 4.0 + people_count / 10, signals)
    if people_count >= 4:
        return PageClass("directory", 3.0 + people_count / 10, signals)
    if interests and (honorifics >= 1 or designations >= 1) and people_count <= 3:
        return PageClass("profile", 4.0, signals)
    # Single-person pages without a "research interests" section, e.g. "Contact Details" + name + e-mail
    profile_marks = re.search(r"contact details|academic qualifications?|educational qualifications?|bio-?data|"
                              r"curriculum vitae|personal profile|profile of", text, re.I)
    if profile_marks and emails >= 1 and (honorifics >= 1 or designations >= 1) and people_count <= 3:
        return PageClass("profile", 3.5, signals)
    if re.search(r"\b(lab|laboratory)\b", low_head):
        return PageClass("laboratory", 1.5, signals)
    if re.search(r"\b(department|division|school|centre|center)\b", low_head):
        return PageClass("department", 1.0, signals)
    return PageClass("other", 0.0, signals)
