"""Indie Hackers ingestion (best-effort).

Indie Hackers is a JS-rendered app with no public API, so this is a best-effort
scrape of the products directory: it extracts links to /product/<slug> from the
server-delivered HTML. Depending on how much IH renders server-side, this may
return few or zero rows — it's resilient (returns 0, never raises) and wired
into the 24h cycle alongside the more reliable sources. To make it robust you'd
plug in IH's Algolia search creds or an authenticated session here.
"""
from __future__ import annotations

import re

import requests
from bs4 import BeautifulSoup

from app.extensions import db
from app.models import Startup, StartupStatus

_URL = "https://www.indiehackers.com/products"
_TIMEOUT = 10
_HEADERS = {"User-Agent": "VentureScopeBot/0.1 (+startup research)"}
_PRODUCT_RE = re.compile(r"^/product/([^/?#]+)")


def ingest_indiehackers(limit: int = 15, fetch_number: int | None = None) -> int:
    try:
        resp = requests.get(_URL, headers=_HEADERS, timeout=_TIMEOUT)
        resp.raise_for_status()
    except requests.RequestException:
        return 0

    fn = fetch_number if fetch_number is not None else Startup.next_fetch_number()
    soup = BeautifulSoup(resp.text, "html.parser")
    seen: set[str] = set()
    upserted = 0
    for anchor in soup.find_all("a", href=True):
        match = _PRODUCT_RE.match(anchor["href"])
        if not match:
            continue
        slug = match.group(1)
        if slug in seen:
            continue
        seen.add(slug)
        name = " ".join(anchor.get_text().split()) or slug.replace("-", " ").title()

        startup = Startup.query.filter_by(source="indiehackers", source_id=slug).first()
        if startup is None:
            startup = Startup(source="indiehackers", source_id=slug, fetch_number=fn)
            db.session.add(startup)
        startup.name = name
        startup.url = f"https://www.indiehackers.com/product/{slug}"
        startup.description = startup.description or name
        startup.raw_data = {**(startup.raw_data or {}), "ih_slug": slug}
        if startup.status != StartupStatus.SCORED:
            startup.status = StartupStatus.PENDING
        upserted += 1
        if upserted >= limit:
            break

    db.session.commit()
    return upserted
