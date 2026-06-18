"""Application configuration, loaded from environment variables."""
from __future__ import annotations

import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


def _clean(value: str | None) -> str | None:
    """Treat empty-string env vars as unset so defaults below apply."""
    return value if value else None


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-only-change-me"

    SQLALCHEMY_DATABASE_URI = _clean(os.environ.get("DATABASE_URL")) or (
        "sqlite:///growthfactory.db"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Neon (serverless Postgres) drops idle/old connections; pre_ping replaces a
    # dead connection before use and recycle retires them proactively. Without
    # this, long sequential jobs hit "connection already closed" mid-run.
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 300}

    # Scoring engine
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
    SCORING_MODEL = _clean(os.environ.get("SCORING_MODEL")) or "claude-opus-4-8"

    # External services
    GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")

    # CORS / links
    FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173")
    # Public base URL of the frontend, used to build email verification links.
    # Defaults to FRONTEND_ORIGIN; set to http://localhost:8080 for Docker.
    APP_PUBLIC_URL = os.environ.get("APP_PUBLIC_URL") or FRONTEND_ORIGIN

    # Session cookie (used for login). HTTPONLY keeps JS from reading it;
    # SameSite=Lax is fine here because the frontend and API are same-site
    # (same localhost domain in dev, same origin behind nginx in Docker).
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(days=14)

    # Email (verification links). If SMTP_HOST is unset, the link is logged to
    # the backend console instead of sent — fine for local dev.
    SMTP_HOST = _clean(os.environ.get("SMTP_HOST"))
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USER = _clean(os.environ.get("SMTP_USER"))
    SMTP_PASSWORD = _clean(os.environ.get("SMTP_PASSWORD"))
    MAIL_FROM = os.environ.get("MAIL_FROM", "no-reply@growthfactory.local")

    # Token lifetimes (seconds).
    VERIFY_TOKEN_MAX_AGE = 24 * 60 * 60
    RESET_TOKEN_MAX_AGE = 60 * 60  # password reset links expire in 1 hour

    # Background ingest scheduler (started in create_app). Enabled only when
    # ENABLE_SCHEDULER=1 — the Docker image sets this for the gunicorn process
    # only, so CLI commands and local `flask run` don't spawn the thread.
    ENABLE_SCHEDULER = os.environ.get("ENABLE_SCHEDULER") == "1"
    SCHEDULER_INTERVAL = int(os.environ.get("SCHEDULER_INTERVAL", str(24 * 60 * 60)))
    # Max rows pulled per source (HN, Product Hunt, GitHub Trending, Indie Hackers).
    SCHEDULER_PER_SOURCE = int(os.environ.get("SCHEDULER_PER_SOURCE", "15"))
    SCHEDULER_MIN_POINTS = int(os.environ.get("SCHEDULER_MIN_POINTS", "0"))
    # Auto-score newly ingested startups each cycle (the "--score" behavior).
    SCHEDULER_SCORE = os.environ.get("SCHEDULER_SCORE", "1") == "1"
    # Cap on startups scored per cycle (keeps daily token spend bounded).
    SCHEDULER_SCORE_LIMIT = int(os.environ.get("SCHEDULER_SCORE_LIMIT", "100"))
