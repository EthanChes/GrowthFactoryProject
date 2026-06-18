"""Hacker News ingestion, targeting startup launches.

Uses HN's Algolia search API filtered to **Show HN** posts and sorted by date
(`search_by_date`), so we get actual startup/product launches with the newest
first — exactly what the 24h scheduler wants to prioritize. Each qualifying post
is enriched with a homepage excerpt and upserted as a PENDING startup; scoring
is a separate step (see cli.score_pending).

No API key required.
"""
from __future__ import annotations

import requests

from app.extensions import db
from app.ingestion.crawler import clean_text, fetch_homepage_info
from app.models import Startup, StartupStatus

_SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
_TIMEOUT = 10


def ingest_hackernews(
    limit: int = 50, min_points: int = 0, fetch_number: int | None = None
) -> int:
    """Ingest up to ``limit`` recent Show HN launches. Returns rows upserted.

    ``min_points`` is a floor on HN points (0 by default — newest launches have
    few points, so prioritizing recency means a low/zero threshold).
    """
    fn = fetch_number if fetch_number is not None else Startup.next_fetch_number()
    try:
        resp = requests.get(
            _SEARCH,
            params={"tags": "show_hn", "hitsPerPage": limit},
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
    except requests.RequestException:
        return 0

    upserted = 0
    for hit in resp.json().get("hits", []):
        url = hit.get("url")
        points = hit.get("points") or 0
        # Show HN posts without an external URL are usually text-only "ask"-style
        # launches; skip them since we can't crawl a product site.
        if not url or points < min_points:
            continue

        source_id = str(hit["objectID"])
        startup = Startup.query.filter_by(source="hn", source_id=source_id).first()
        if startup is None:
            startup = Startup(source="hn", source_id=source_id, fetch_number=fn)
            db.session.add(startup)

        # Strip the conventional "Show HN: " prefix for a cleaner name.
        title = (hit.get("title") or "").removeprefix("Show HN: ")
        startup.name = title
        startup.url = url
        startup.hn_points = points
        # HN story_text is HTML; strip it. The scoring step later replaces this
        # with a Haiku-written summary (see scoring/engine.py).
        startup.description = startup.description or clean_text(hit.get("story_text")) or title
        # One homepage fetch yields both the excerpt (scoring evidence) and the
        # contact info (emails + social links) shown on the detail page.
        info = fetch_homepage_info(url)
        startup.raw_data = {
            **(startup.raw_data or {}),
            "hn_title": hit.get("title"),
            "hn_object_id": hit["objectID"],
            "hn_created_at": hit.get("created_at"),
            "homepage_excerpt": info["excerpt"],
            "contact": info["contact"],
        }
        if startup.status != StartupStatus.SCORED:
            startup.status = StartupStatus.PENDING
        upserted += 1

    db.session.commit()
    return upserted
