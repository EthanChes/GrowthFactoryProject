"""Lightweight website crawler.

Fetches a startup's homepage once and extracts (a) a short plain-text excerpt
for the scoring engine and (b) contact info (emails + social/contact links) to
show on the startup detail page. Deliberately minimal: single page, no JS
rendering, hard size/time caps. Failures return empty results rather than
raising — a missing excerpt/contact should never block ingestion.
"""
from __future__ import annotations

import html
import re

import requests
from bs4 import BeautifulSoup

_TAG_RE = re.compile(r"<[^>]+>")


def clean_text(raw: str | None) -> str | None:
    """Strip HTML tags + unescape entities from a snippet (e.g. HN story_text).

    HN's API returns descriptions with markup like ``<p>`` and ``&#x27;``; this
    turns that into clean plain text for display/scoring.
    """
    if not raw:
        return None
    text = _TAG_RE.sub(" ", raw)
    text = html.unescape(text)
    text = " ".join(text.split())
    return text or None

_TIMEOUT = 8
_MAX_CHARS = 4000
_HEADERS = {"User-Agent": "GrowthFactoryBot/0.1 (+startup research)"}

_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
# Junk that matches the email regex but isn't a contact (asset filenames, etc).
_EMAIL_JUNK = (".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp", ".ico")
# Social/contact platforms -> normalized name.
_SOCIAL = {
    "twitter.com": "twitter",
    "x.com": "twitter",
    "linkedin.com": "linkedin",
    "github.com": "github",
    "discord.gg": "discord",
    "discord.com": "discord",
    "t.me": "telegram",
    "mastodon": "mastodon",
    "facebook.com": "facebook",
    "instagram.com": "instagram",
    "youtube.com": "youtube",
}


def _empty() -> dict:
    return {"excerpt": None, "contact": {"emails": [], "links": {}}}


def fetch_homepage_info(url: str) -> dict:
    """Return ``{"excerpt": str|None, "contact": {"emails": [...], "links": {...}}}``."""
    try:
        resp = requests.get(url, timeout=_TIMEOUT, headers=_HEADERS)
        resp.raise_for_status()
    except requests.RequestException:
        return _empty()

    soup = BeautifulSoup(resp.text, "html.parser")

    # --- contact: emails (mailto links + raw-text matches) ---
    emails: set[str] = set()
    for a in soup.select('a[href^="mailto:"]'):
        emails.add(a["href"][len("mailto:"):].split("?")[0].strip())
    for match in _EMAIL_RE.findall(resp.text):
        emails.add(match)
    clean_emails = sorted(
        e for e in emails if e and not e.lower().endswith(_EMAIL_JUNK)
    )[:5]

    # --- contact: social/community links ---
    links: dict[str, str] = {}
    for a in soup.find_all("a", href=True):
        href = a["href"]
        for domain, name in _SOCIAL.items():
            if domain in href and name not in links:
                links[name] = href

    # --- excerpt (strip non-content tags first) ---
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = " ".join(soup.get_text(separator=" ").split())

    return {
        "excerpt": text[:_MAX_CHARS] if text else None,
        "contact": {"emails": clean_emails, "links": links},
    }


def fetch_homepage_excerpt(url: str) -> str | None:
    """Backwards-compatible helper: just the excerpt."""
    return fetch_homepage_info(url)["excerpt"]
