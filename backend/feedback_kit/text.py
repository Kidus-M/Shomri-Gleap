"""Small text helpers: titles, tokens and similarity for duplicate and FAQ matching."""

from __future__ import annotations

import re
from typing import Any, Iterable

STOP = set(
    "a an and are as at be but by can could did do does for from has have how i if in is it its me my no not of on or "
    "our please so that the their them then there this to was we were what when where which who why will with would you "
    "your just get got any some also after before into out up down here very really still again".split()
)


def title_from(text: str, limit: int = 80) -> str:
    first = re.split(r"[\n.!?]", text.strip(), maxsplit=1)[0].strip()
    if len(first) > limit:
        first = first[: limit - 1].rstrip() + "…"
    return first or "Untitled report"


def tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    out = set()
    for w in words:
        if w in STOP or len(w) < 3:
            continue
        out.add(w[:-1] if w.endswith("s") and len(w) > 4 else w)
    return out


def similarity(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def best_matches(query: str, items: Iterable[dict[str, Any]], key, threshold: float = 0.12, limit: int = 5):
    scored = []
    q = tokens(query)
    if not q:
        return []
    for item in items:
        t = tokens(key(item))
        if not t:
            continue
        # Overlap relative to the query, so short searches still match long texts.
        score = len(q & t) / max(len(q), 1) * 0.7 + (len(q & t) / len(q | t)) * 0.3
        if score >= threshold:
            scored.append((score, item))
    scored.sort(key=lambda s: s[0], reverse=True)
    return [(round(s, 3), i) for s, i in scored[:limit]]
