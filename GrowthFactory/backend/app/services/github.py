"""GitHub repo discovery for a startup.

Queries the GitHub search API for repositories relevant to a startup's name and
caches the top results into ``startup.raw_data['github_repos']``. Uses the
optional GITHUB_TOKEN to lift the rate limit (60/hr anon -> 5000/hr).
"""
from __future__ import annotations

import requests
from flask import current_app

from app.extensions import db
from app.models import Startup

_SEARCH = "https://api.github.com/search/repositories"
_TIMEOUT = 10


def find_repos(startup: Startup, limit: int = 5) -> list[dict]:
    """Find and cache the top GitHub repos related to ``startup``."""
    headers = {"Accept": "application/vnd.github+json"}
    token = current_app.config.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    query = startup.name or ""
    try:
        resp = requests.get(
            _SEARCH,
            params={"q": query, "sort": "stars", "per_page": limit},
            headers=headers,
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
    except requests.RequestException:
        return (startup.raw_data or {}).get("github_repos", [])

    repos = [
        {
            "full_name": r["full_name"],
            "html_url": r["html_url"],
            "description": r.get("description"),
            "stars": r.get("stargazers_count", 0),
            "language": r.get("language"),
        }
        for r in resp.json().get("items", [])[:limit]
    ]

    startup.raw_data = {**(startup.raw_data or {}), "github_repos": repos}
    db.session.commit()
    return repos
