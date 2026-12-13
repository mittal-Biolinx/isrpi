"""Name normalisation and designation classification."""
from __future__ import annotations

import re
import unicodedata

HONORIFICS = ["prof. dr.", "prof dr", "professor", "prof.", "prof", "dr.", "dr", "mr.", "mr", "ms.", "ms",
              "mrs.", "mrs", "shri", "smt.", "smt", "sri", "er.", "km."]
_HON_RE = re.compile(r"^(?:(?:" + "|".join(re.escape(h) for h in sorted(HONORIFICS, key=len, reverse=True)) + r")\s+)+", re.I)
_QUAL_RE = re.compile(r",?\s*\b(ph\.?\s?d\.?|m\.?\s?sc\.?|m\.?\s?tech\.?|m\.?\s?pharm\.?|b\.?\s?tech\.?|mbbs|md|m\.?d\.?|frcs|fna|fasc|fnasc|dsc|d\.sc\.?|m\.?\s?phil\.?)\b\.?", re.I)

QUALIFICATION_ORDER = ["phd", "md", "dsc", "mphil", "mtech", "mpharm", "msc", "mbbs", "btech"]


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def clean_name(raw: str) -> tuple[str, str]:
    """Return (display_name, honorific) with qualifications removed."""
    s = re.sub(r"\s+", " ", raw or "").strip(" ,;:-|")
    s = re.sub(r"^(Dr|Prof)\.?\s*\((?:Mrs?|Ms|Smt|Shri|Kum)\.?\)\s*", r"\1. ", s, flags=re.I)  # "Dr.(Ms.) Name"
    m = _HON_RE.match(s)
    hon = m.group(0).strip() if m else ""
    s = s[m.end():] if m else s
    s = _QUAL_RE.sub("", s)
    s = re.sub(r"\s*\(.*?\)\s*", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" ,;:-|")
    return s, hon


def name_key(name: str) -> str:
    """Normalised key: lower, no accents/punctuation, initials collapsed."""
    s = strip_accents(clean_name(name)[0]).lower()
    s = re.sub(r"[^a-z\s]", " ", s)
    return " ".join(s.split())


def name_tokens(name: str) -> list[str]:
    return name_key(name).split()


def extract_qualifications(text: str) -> list[str]:
    found = []
    for m in _QUAL_RE.finditer(text or ""):
        q = re.sub(r"[^a-z]", "", m.group(1).lower())
        if q == "dsc":
            q = "dsc"
        if q not in found:
            found.append(q)
    return found


def highest_qualification(quals: list[str]) -> str | None:
    for q in QUALIFICATION_ORDER:
        if q in quals:
            return {"phd": "PhD", "md": "MD", "dsc": "DSc", "mphil": "MPhil", "mtech": "MTech", "mpharm": "MPharm",
                    "msc": "MSc", "mbbs": "MBBS", "btech": "BTech"}[q]
    return None


# Order matters: most specific first.
DESIGNATION_RULES: list[tuple[str, str]] = [
    (r"\bchief scientist\b", "principal_scientist"),
    (r"\b(senior )?principal scientist\b", "principal_scientist"),
    (r"\bdirector\b(?! of studies)", "research_director"),
    (r"\bhead of (the )?(lab|laboratory|division|group)|\blab(oratory)? head|\bgroup leader\b", "lab_head"),
    (r"\bprincipal investigator\b|\bPI\b", "principal_investigator"),
    (r"\bassociate professor\b", "associate_professor"),
    (r"\bassistant professor\b", "assistant_professor"),
    (r"\b(adjunct |visiting |emeritus |distinguished |inspire )?professor\b", "professor"),
    (r"\bsenior research fellow\b|\bSRF\b", "srf"),
    (r"\bjunior research fellow\b|\bJRF\b", "jrf"),
    (r"\bresearch scholar\b|\bph\.?\s?d\.? (scholar|student|candidate)\b|\bdoctoral (student|scholar|candidate)\b", "phd_scholar"),
    (r"\bpost[- ]?doc(toral)?( fellow| researcher)?\b|\bresearch fellow \(post", "postdoc"),
    (r"\bproject scientist\b|\bproject associate\b|\bproject (fellow|officer)\b", "project_scientist"),
    (r"\bresearch associate\b|\bRA\b", "research_associate"),
    (r"\btechnical officer\b|\btechnical assistant\b|\btechnologist\b|\bsenior technical\b", "technical_officer"),
    (r"\bresearch officer\b|\bscientific officer\b|\bmedical officer \(research\)", "research_officer"),
    (r"\b(senior |junior )?scientist\b|\bscientist[- ]?[a-h]\b|\bscientist [ivx]+\b|\bsenior scientific officer\b", "permanent_scientist"),
    (r"\blecturer\b|\breader\b|\bfaculty\b", "assistant_professor"),
]
_DES_RE = [(re.compile(p, re.I), c) for p, c in DESIGNATION_RULES]

DESIGNATION_HINT = re.compile(
    r"\b(professor|scientist|director|lecturer|reader|fellow|scholar|post[- ]?doc|research associate|"
    r"research officer|technical officer|principal investigator|group leader|head|faculty|JRF|SRF|"
    r"project (associate|scientist)|ph\.?\s?d\.?\s+(?:scholar|student|candidate))\b", re.I)


NON_RESEARCH = re.compile(
    r"\b(administrative|administration|section officer|accounts?|finance|purchase|stores?|stenographer|clerk|driver|"
    r"multi[- ]?tasking|MTS|attendant|peon|security|receptionist|personal (assistant|secretary)|private secretary|"
    r"upper division|lower division|UDC|LDC|hindi officer|office assistant|junior assistant|senior assistant|"
    r"assistant grade|caretaker|canteen|housekeeping|estate|legal officer|vigilance)\b", re.I)


def is_non_research(designation: str | None) -> bool:
    """Administrative / support posts are not researchers (they are not listed in the directory)."""
    return bool(designation and NON_RESEARCH.search(designation) and not DESIGNATION_HINT.search(designation))


def normalise_designation(d: str | None) -> str | None:
    if not d:
        return None
    d = re.split(r",\s*(?=(?:Department|Dept\.?|Division|Centre|Center|School|Laboratory|Unit|Institute)\b)", d)[0]
    d = re.sub(r"\s+", " ", d).strip(" ,;:-|")
    return d or None


def classify_designation(designation: str | None) -> str:
    if not designation:
        return "other"
    for rx, cat in _DES_RE:
        if rx.search(designation):
            return cat
    return "other"


def is_pi_designation(designation: str | None) -> bool:
    if not designation:
        return False
    return bool(re.search(r"principal investigator|group leader|lab(oratory)? head|head of (the )?lab", designation, re.I))


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
OBFUSCATED_EMAIL_RE = re.compile(
    r"([A-Za-z0-9._%+-]+)\s*(?:\[\s*at\s*\]|\(\s*at\s*\)|\s+at\s+|\[@\])\s*([A-Za-z0-9-]+(?:\s*(?:\[\s*dot\s*\]|\(\s*dot\s*\)|\.|\s+dot\s+)\s*[A-Za-z0-9-]+)+)", re.I)


def find_emails(text: str) -> list[str]:
    out = [e.rstrip(".") for e in EMAIL_RE.findall(text or "")]
    for user, dom in OBFUSCATED_EMAIL_RE.findall(text or ""):
        dom = re.sub(r"\s*(?:\[\s*dot\s*\]|\(\s*dot\s*\)|\s+dot\s+)\s*", ".", dom, flags=re.I).replace(" ", "")
        out.append(f"{user}@{dom}")
    seen, res = set(), []
    for e in out:
        el = e.lower()
        if el not in seen:
            seen.add(el)
            res.append(el)
    return res


FREE_MAIL = {"gmail.com", "yahoo.com", "yahoo.co.in", "hotmail.com", "outlook.com", "rediffmail.com", "live.com",
             "icloud.com", "protonmail.com", "aol.com", "ymail.com", "mail.com", "zoho.com"}
# Government / research / academic domains in India: an e-mail published on an official page with one of
# these suffixes is an institutional address (e.g. a CSMCRI scientist on csir.res.in).
OFFICIAL_SUFFIXES = (".gov.in", ".nic.in", ".res.in", ".ac.in", ".edu.in", ".ernet.in", ".org.in")


def official_email_ok(email: str, domain: str | None) -> bool:
    """Keep only institutional e-mails: the institution's own domain or an Indian government/academic domain.
    Free-mail addresses are treated as personal and dropped."""
    if not email or "@" not in email:
        return False
    host = email.split("@")[-1].lower()
    if host in FREE_MAIL:
        return False
    return (bool(domain) and email_on_domain(email, domain)) or host.endswith(OFFICIAL_SUFFIXES)


_PHONE_LABEL = re.compile(r"\b(phone|telephone|tel|ph|office|off|landline|ext|extn|extension|contact\s*(?:no|number))\b\.?\s*(?:no\.?)?\s*[:\-\u2013]?\s*", re.I)
_NO_PHONE_LABEL = re.compile(r"\b(mobile|mob|cell|cellphone|whatsapp|fax|residence|res\.|home)\b", re.I)
_NUM = re.compile(r"(?:\+?91[\s\-]?)?(?:\(?0\d{2,4}\)?[\s\-/]?)?\d[\d\s\-/]{3,14}\d(?:\s*(?:ext|extn|x)\.?\s*\d{2,5})?", re.I)


def _is_mobile(num: str) -> bool:
    d = re.sub(r"\D", "", num)
    d = d[2:] if len(d) == 12 and d.startswith("91") else d[1:] if len(d) == 11 and d.startswith("0") else d
    return len(d) == 10 and d[0] in "6789"


def _clean_phone(num: str) -> str | None:
    n = re.sub(r"\s+", " ", num).strip(" /-,;")
    digits = re.sub(r"\D", "", n)
    if len(digits) < 4 or len(digits) > 15 or _is_mobile(n):
        return None
    if re.fullmatch(r"(19|20)\d{2}(\s*[-/]\s*(19|20)?\d{2})?", n):  # years, year ranges
        return None
    return n


def find_phones(text: str, lines: list[str] | None = None, near_email: bool = False) -> list[str]:
    """Office/landline numbers as written on the page (no STD code is added). Mobile numbers, fax and
    residence numbers are never collected. Unlabelled numbers are accepted only from contact lines next to
    an e-mail (near_email), e.g. CSMCRI profiles show "/ 241422" under the e-mail."""
    out: list[str] = []
    for line in (lines if lines is not None else re.split(r"\n|\s{3,}|\|", text)):
        if _NO_PHONE_LABEL.search(line) and not _PHONE_LABEL.search(line):
            continue
        m = _PHONE_LABEL.search(line)
        if m:
            seg = line[m.end():]
            seg = _NO_PHONE_LABEL.split(seg)[0]
            for num in _NUM.findall(seg):
                c = _clean_phone(num)
                if c and c not in out:
                    out.append(c)
        elif near_email and re.fullmatch(r"[\s/+\-()0-9,.]*(?:ext\.?\s*\d+)?", line, re.I) and re.search(r"\d{4}", line):
            for part in re.split(r",", line):
                c = _clean_phone(part)
                if c and c not in out:
                    out.append(c)
    return out[:3]


def email_on_domain(email: str, domain: str) -> bool:
    if not email or not domain:
        return False
    host = email.split("@")[-1].lower()
    d = domain.lower().removeprefix("www.")
    # match registrable part, e.g. ccmb.res.in vs mail.ccmb.res.in
    return host == d or host.endswith("." + d) or d.endswith("." + host)


ORCID_RE = re.compile(r"\b(\d{4}-\d{4}-\d{4}-\d{3}[\dX])\b")


def orcid_checksum_ok(orcid: str) -> bool:
    digits = orcid.replace("-", "")
    if len(digits) != 16:
        return False
    total = 0
    for ch in digits[:-1]:
        total = (total + int(ch)) * 2
    check = (12 - total % 11) % 11
    return digits[-1] == ("X" if check == 10 else str(check))
