"""Taxonomy classification of researchers from documented text, with stored reasoning."""
from __future__ import annotations

import re
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Researcher, ResearcherSpecialisation, TaxonomyNode


def _compile(term: str) -> re.Pattern:
    return re.compile(r"(?<![a-z0-9])" + re.escape(term.lower()).replace(r"\ ", r"[\s\-]+") + r"(?![a-z0-9])")


@lru_cache(maxsize=1)
def _noop():
    return None


def load_matchers(db: Session) -> list[tuple[TaxonomyNode, list[tuple[str, re.Pattern]]]]:
    nodes = db.scalars(select(TaxonomyNode)).all()
    return [(n, [(t, _compile(t)) for t in ([n.name.lower()] + list(n.synonyms or [])) if t]) for n in nodes]


def classify_text(text: str, matchers) -> list[dict]:
    """Return [{node, score, terms}] for every node matched in text."""
    low = (text or "").lower()
    if not low.strip():
        return []
    hits = []
    for node, pats in matchers:
        terms = sorted({t for t, rx in pats if rx.search(low)})
        if terms:
            # longer / more specific phrases weigh more
            score = min(1.0, 0.35 + 0.15 * len(terms) + 0.05 * max(len(t.split()) for t in terms))
            hits.append({"node": node, "score": round(score, 2), "terms": terms})
    return hits


def classify_researcher(db: Session, r: Researcher, matchers=None, evidence_id: int | None = None) -> int:
    matchers = matchers or load_matchers(db)
    from ..models import PhdRecord
    phd = db.scalars(select(PhdRecord).where(PhdRecord.scholar_id == r.id)).all() if r.id else []
    parts = [("documented research interests", r.research_interests or ""),
             ("keywords", " ; ".join(r.keywords or [])),
             ("PhD topic / thesis title", " ; ".join(f"{p.topic or ''} {p.thesis_title or ''}" for p in phd))]
    existing = {s.node_id: s for s in r.specialisations}
    n = 0
    for label, text in parts:
        for h in classify_text(text, matchers):
            node = h["node"]
            reason = f"Matched {', '.join(repr(t) for t in h['terms'])} in {label}."
            if node.id in existing:
                s = existing[node.id]
                if h["score"] > s.score:
                    s.score, s.matched_terms, s.reasoning = h["score"], h["terms"], reason
                continue
            s = ResearcherSpecialisation(researcher=r, node_id=node.id, score=h["score"], matched_terms=h["terms"],
                                         reasoning=reason, method="keyword", evidence_id=evidence_id)
            db.add(s)
            existing[node.id] = s
            n += 1
            # also credit the parent discipline
            if node.parent_id and node.parent_id not in existing:
                ps = ResearcherSpecialisation(researcher=r, node_id=node.parent_id, score=round(h["score"] * 0.8, 2),
                                              matched_terms=h["terms"], reasoning=f"Parent of {node.name}. " + reason,
                                              method="keyword", evidence_id=evidence_id)
                db.add(ps)
                existing[node.parent_id] = ps
    return n


def expand_query_terms(db: Session, phrase: str) -> tuple[list[str], list[int]]:
    """Expand a topic phrase using taxonomy synonyms. Returns (terms, matched node ids)."""
    phrase_l = phrase.lower().strip()
    terms = {phrase_l}
    node_ids = []
    for node, pats in load_matchers(db):
        names = [t for t, _ in pats]
        if any(_compile(t).search(phrase_l) for t in names) or any(_compile(phrase_l).search(t) for t in names):
            node_ids.append(node.id)
            terms.update(names)
            # include children
            for child in db.scalars(select(TaxonomyNode).where(TaxonomyNode.parent_id == node.id)):
                node_ids.append(child.id)
    return sorted(terms, key=len, reverse=True), sorted(set(node_ids))
