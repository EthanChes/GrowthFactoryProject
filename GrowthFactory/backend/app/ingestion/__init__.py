"""Ingestion package.

Each source module exposes one ``ingest_*`` function that upserts PENDING
startups and returns a count. ``ingest_all`` runs every source resiliently (a
failing source contributes 0, never aborts the others) and is what the 24h
scheduler calls.
"""
from __future__ import annotations

import logging

from app.ingestion.crawler import (
    clean_text,
    fetch_homepage_excerpt,
    fetch_homepage_info,
)
from app.ingestion.github_trending import ingest_github_trending
from app.ingestion.hackernews import ingest_hackernews
from app.ingestion.indiehackers import ingest_indiehackers
from app.ingestion.producthunt import ingest_producthunt
from app.models import Startup

_log = logging.getLogger(__name__)

# (name, callable). The wrapper lambdas normalize signatures; `fn` is the shared
# fetch number for this cycle, so all sources in one ingest_all share it.
SOURCES = [
    ("hackernews", lambda ps, mp, fn: ingest_hackernews(limit=ps, min_points=mp, fetch_number=fn)),
    ("producthunt", lambda ps, mp, fn: ingest_producthunt(limit=ps, fetch_number=fn)),
    ("github", lambda ps, mp, fn: ingest_github_trending(limit=ps, fetch_number=fn)),
    ("indiehackers", lambda ps, mp, fn: ingest_indiehackers(limit=ps, fetch_number=fn)),
]


def ingest_all(per_source: int = 15, min_points: int = 0) -> dict[str, int]:
    """Run every source with one shared fetch number. Returns {source: rows}."""
    fetch_number = Startup.next_fetch_number()
    results: dict[str, int] = {}
    for name, fn in SOURCES:
        try:
            results[name] = fn(per_source, min_points, fetch_number)
        except Exception:  # noqa: BLE001 - one bad source must not stop the rest
            _log.exception("ingest source %s failed", name)
            results[name] = 0
    return results


__all__ = [
    "clean_text",
    "fetch_homepage_excerpt",
    "fetch_homepage_info",
    "ingest_all",
    "ingest_github_trending",
    "ingest_hackernews",
    "ingest_indiehackers",
    "ingest_producthunt",
]
