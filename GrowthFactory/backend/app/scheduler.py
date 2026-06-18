"""In-process background scheduler.

Started from ``create_app`` when ``ENABLE_SCHEDULER`` is set (the Docker image
sets that for the gunicorn process only). Runs one ingest(+score) cycle on boot,
then every ``SCHEDULER_INTERVAL`` seconds. Uses a daemon thread so it dies with
the process and never blocks shutdown.

Each cycle ingests from ALL sources (Hacker News, Product Hunt, GitHub Trending,
Indie Hackers) and scores the newly-pending startups.

Gunicorn runs with a single worker (see backend/Dockerfile) so exactly one
scheduler thread exists; raising the worker count would duplicate it.
"""
from __future__ import annotations

import threading
import time

from flask import Flask

from app.extensions import db
from app.ingestion import ingest_all
from app.models import Startup, StartupStatus
from app.scoring import score_startup


def ingest_cycle(
    app: Flask,
    *,
    per_source: int = 15,
    min_points: int = 0,
    score: bool = True,
    score_limit: int = 100,
) -> None:
    """One ingest pass across all sources (+optional scoring of new startups)."""
    with app.app_context():
        results = ingest_all(per_source=per_source, min_points=min_points)
        total = sum(results.values())
        app.logger.info("[scheduler] ingested %s startups by source: %s", total, results)
        if not score:
            return
        pending = (
            Startup.query.filter_by(status=StartupStatus.PENDING)
            .limit(score_limit)
            .all()
        )
        app.logger.info("[scheduler] scoring %s pending startups", len(pending))
        for startup in pending:
            try:
                score_startup(startup)
            except Exception as exc:  # noqa: BLE001 - keep the cycle alive
                app.logger.warning("[scheduler] score failed for %s: %s", startup.name, exc)
                db.session.rollback()  # clear any broken transaction first
                try:
                    fresh = db.session.get(Startup, startup.id)
                    if fresh is not None:
                        fresh.status = StartupStatus.FAILED
                        db.session.commit()
                except Exception:  # noqa: BLE001
                    db.session.rollback()


def start_scheduler(app: Flask) -> None:
    interval = app.config["SCHEDULER_INTERVAL"]
    per_source = app.config["SCHEDULER_PER_SOURCE"]
    min_points = app.config["SCHEDULER_MIN_POINTS"]
    score = app.config["SCHEDULER_SCORE"]
    score_limit = app.config["SCHEDULER_SCORE_LIMIT"]

    def loop() -> None:
        while True:
            try:
                ingest_cycle(
                    app,
                    per_source=per_source,
                    min_points=min_points,
                    score=score,
                    score_limit=score_limit,
                )
            except Exception:  # noqa: BLE001 - never let the loop die
                app.logger.exception("[scheduler] cycle crashed")
            time.sleep(interval)

    thread = threading.Thread(target=loop, daemon=True, name="ingest-scheduler")
    thread.start()
    app.logger.info(
        "[scheduler] started; interval=%ss per_source=%s score=%s",
        interval, per_source, score,
    )
