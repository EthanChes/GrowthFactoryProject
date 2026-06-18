"""Find startups similar to a given one.

Initial implementation is a transparent SQL heuristic: same dominant criterion
strengths and nearby overall score, with a keyword overlap on name/description.
This is intentionally simple and dependency-free; swap in embeddings later by
storing a vector on Startup.raw_data and ranking by cosine similarity.
"""
from __future__ import annotations

import re

from app.models import Startup, StartupStatus

_WORD = re.compile(r"[a-z0-9]+")


def _tokens(text: str | None) -> set[str]:
    return set(_WORD.findall((text or "").lower())) if text else set()


def find_similar(startup: Startup, limit: int = 5) -> list[dict]:
    """Return up to ``limit`` startups ranked by a simple similarity score."""
    target_tokens = _tokens(startup.name) | _tokens(startup.description)
    target_score = startup.overall_score or 0.0

    candidates = (
        Startup.query.filter(
            Startup.id != startup.id,
            Startup.status == StartupStatus.SCORED,
        ).all()
    )

    ranked = []
    for cand in candidates:
        cand_tokens = _tokens(cand.name) | _tokens(cand.description)
        overlap = len(target_tokens & cand_tokens)
        score_gap = abs((cand.overall_score or 0.0) - target_score)
        # Higher keyword overlap and smaller score gap => more similar.
        similarity = overlap * 10 - score_gap
        ranked.append((similarity, cand))

    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [cand.to_dict(include_scores=False) for _, cand in ranked[:limit]]
