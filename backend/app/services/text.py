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
