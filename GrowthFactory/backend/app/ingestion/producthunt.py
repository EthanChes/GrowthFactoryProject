"""Product Hunt ingestion via the public feed.

Parses Product Hunt's public feed (no API token needed) for the newest products
and upserts them as startups (source="producthunt"). Tolerant of RSS vs Atom
shapes. Resilient: returns 0 on any failure.

For richer data (maker, votes, the product's own URL) you'd use the Product Hunt
GraphQL API with a developer token — wire that in here if you get one.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

import requests

from app.extensions import db
from app.ingestion.crawler import clean_text
from app.models import Startup, StartupStatus

_FEED = "https://www.producthunt.com/feed"
_TIMEOUT = 10
_HEADERS = {"User-Agent": "VentureScopeBot/0.1 (+startup research)"}


def _local(tag: str) -> str:
    return tag.split("}")[-1]  # strip XML namespace


def _child(el, *names: str) -> str | None:
    for child in el:
        if _local(child.tag) in names:
            text = (child.text or "").strip()
            return text or child.get("href")  # Atom <link href=...>
    return None


def ingest_producthunt(limit: int = 15, fetch_number: int | None = None) -> int:
    try:
        resp = requests.get(_FEED, headers=_HEADERS, timeout=_TIMEOUT)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
    except (requests.RequestException, ET.ParseError):
        return 0

    fn = fetch_number if fetch_number is not None else Startup.next_fetch_number()
    items = [el for el in root.iter() if _local(el.tag) in ("item", "entry")]
    upserted = 0
    for el in items[:limit]:
        title = _child(el, "title")
        link = _child(el, "link")
        description = clean_text(_child(el, "description", "summary", "content"))
        if not title or not link:
            continue

        startup = Startup.query.filter_by(source="producthunt", source_id=link).first()
        if startup is None:
            startup = Startup(source="producthunt", source_id=link, fetch_number=fn)
            db.session.add(startup)
        startup.name = title
        startup.url = link
        startup.description = startup.description or description or title
        startup.raw_data = {**(startup.raw_data or {}), "producthunt_url": link}
        if startup.status != StartupStatus.SCORED:
            startup.status = StartupStatus.PENDING
        upserted += 1

    db.session.commit()
    return upserted
