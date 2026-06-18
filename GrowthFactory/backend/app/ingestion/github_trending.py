"""GitHub Trending ingestion.

Scrapes https://github.com/trending (server-rendered HTML) for today's trending
repositories and upserts them as startups (source="github"). Resilient: returns
0 on any failure rather than raising, so it never breaks the 24h cycle.
"""
from __future__ import annotations

import requests
from bs4 import BeautifulSoup

from app.extensions import db
from app.ingestion.crawler import clean_text
from app.models import Startup, StartupStatus

_URL = "https://github.com/trending"
_TIMEOUT = 10
_HEADERS = {"User-Agent": "VentureScopeBot/0.1 (+startup research)"}


def ingest_github_trending(limit: int = 15, fetch_number: int | None = None) -> int:
    try:
        resp = requests.get(
            _URL, params={"since": "daily"}, headers=_HEADERS, timeout=_TIMEOUT
        )
        resp.raise_for_status()
    except requests.RequestException:
        return 0

    fn = fetch_number if fetch_number is not None else Startup.next_fetch_number()
    soup = BeautifulSoup(resp.text, "html.parser")
    upserted = 0
    for article in soup.select("article.Box-row")[:limit]:
        anchor = article.select_one("h2 a")
        if anchor is None:
            continue
        href = (anchor.get("href") or "").strip()  # "/owner/repo"
        if not href:
            continue
        repo = href.strip("/")
        desc_el = article.select_one("p")
        description = clean_text(desc_el.get_text()) if desc_el else repo

        startup = Startup.query.filter_by(source="github", source_id=repo).first()
        if startup is None:
            startup = Startup(source="github", source_id=repo, fetch_number=fn)
            db.session.add(startup)
        startup.name = repo
        startup.url = f"https://github.com{href}"
        startup.description = startup.description or description or repo
        startup.raw_data = {
            **(startup.raw_data or {}),
            "github_repo": repo,
            "trending_description": description,
        }
        if startup.status != StartupStatus.SCORED:
            startup.status = StartupStatus.PENDING
        upserted += 1

    db.session.commit()
    return upserted
