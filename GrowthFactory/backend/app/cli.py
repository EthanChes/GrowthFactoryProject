"""Custom Flask CLI commands.

    flask --app wsgi db-init                 # create tables + reconcile criteria
    flask --app wsgi ingest-hn --limit 50    # pull Show HN launches (newest first)
    flask --app wsgi score-pending           # LLM-score PENDING (add --all to re-score)
    flask --app wsgi clear-startups --source hn   # delete startups by source
    flask --app wsgi run-scheduler           # standalone loop (the in-app scheduler
                                             #   in create_app is the primary path)
"""
from __future__ import annotations

import time

import click
from flask import Flask, current_app

from app.extensions import db
from app.ingestion import (
    ingest_all,
    ingest_github_trending,
    ingest_hackernews,
    ingest_indiehackers,
    ingest_producthunt,
)
from app.models import SavedStartup, Score, Startup, StartupStatus, User, Visit
from app.scoring import score_startup, seed_criteria


def register_cli(app: Flask) -> None:
    @app.cli.command("db-init")
    def db_init():
        """Create all tables, add any new columns, and reconcile criteria."""
        db.create_all()
        # create_all won't add columns to an existing table, so add fetch_number
        # to legacy rows (Postgres). Fresh DBs already have it from the model;
        # SQLite (tests) starts fresh, so no migration needed there.
        if db.engine.dialect.name == "postgresql":
            from sqlalchemy import text

            db.session.execute(
                text(
                    "ALTER TABLE startups "
                    "ADD COLUMN IF NOT EXISTS fetch_number INTEGER NOT NULL DEFAULT 0"
                )
            )
            db.session.commit()
        added = seed_criteria()
        click.echo(f"Tables ready. Criteria reconciled ({added} new).")

    @app.cli.command("ingest-hn")
    @click.option("--limit", default=50, help="Max stories to ingest.")
    @click.option("--min-points", default=0, help="HN points threshold.")
    def ingest_hn(limit: int, min_points: int):
        """Ingest recent Show HN launches."""
        count = ingest_hackernews(limit=limit, min_points=min_points)
        click.echo(f"Ingested/updated {count} startups.")

    @app.cli.command("ingest-ph")
    @click.option("--limit", default=15, help="Max Product Hunt products.")
    def ingest_ph(limit: int):
        """Ingest newest products from Product Hunt."""
        click.echo(f"Ingested/updated {ingest_producthunt(limit=limit)} startups.")

    @app.cli.command("ingest-github")
    @click.option("--limit", default=15, help="Max trending repos.")
    def ingest_github(limit: int):
        """Ingest today's GitHub Trending repositories."""
        click.echo(f"Ingested/updated {ingest_github_trending(limit=limit)} startups.")

    @app.cli.command("ingest-ih")
    @click.option("--limit", default=15, help="Max Indie Hackers products.")
    def ingest_ih(limit: int):
        """Ingest products from Indie Hackers (best-effort)."""
        click.echo(f"Ingested/updated {ingest_indiehackers(limit=limit)} startups.")

    @app.cli.command("ingest-all")
    @click.option("--per-source", default=15, help="Max rows per source.")
    def ingest_all_cmd(per_source: int):
        """Ingest from every source (HN, Product Hunt, GitHub, Indie Hackers)."""
        results = ingest_all(per_source=per_source)
        for name, count in results.items():
            click.echo(f"  {name}: {count}")
        click.echo(f"Total: {sum(results.values())}")

    @app.cli.command("score-pending")
    @click.option("--limit", default=25, help="Max startups to score this run.")
    @click.option(
        "--all", "score_all", is_flag=True,
        help="Re-score every startup, not just PENDING (e.g. after criteria changes).",
    )
    def score_pending(limit: int, score_all: bool):
        """Run LLM scoring on PENDING startups (or all with --all)."""
        _score(limit, score_all)

    @app.cli.command("clear-startups")
    @click.option(
        "--source",
        default=None,
        help="Only delete startups from this source (e.g. hn). Omit to delete ALL.",
    )
    def clear_startups(source: str | None):
        """Delete startups (and their scores + saved refs) by source."""
        query = Startup.query
        if source:
            query = query.filter_by(source=source)
        ids = [s.id for s in query.all()]
        if not ids:
            click.echo("No matching startups.")
            return
        SavedStartup.query.filter(SavedStartup.startup_id.in_(ids)).delete(
            synchronize_session=False
        )
        Score.query.filter(Score.startup_id.in_(ids)).delete(synchronize_session=False)
        Startup.query.filter(Startup.id.in_(ids)).delete(synchronize_session=False)
        db.session.commit()
        label = f" from source={source}" if source else ""
        click.echo(f"Deleted {len(ids)} startups{label}.")

    @app.cli.command("run-scheduler")
    @click.option("--interval", default=86400, help="Seconds between runs (default 24h).")
    @click.option("--per-source", default=15, help="Max rows per source per run.")
    @click.option("--score/--no-score", default=True, help="Also score new startups.")
    @click.option("--score-limit", default=100, help="Max startups scored per run.")
    def run_scheduler(interval: int, per_source: int, score: bool, score_limit: int):
        """Standalone ingest loop. The in-app scheduler (create_app) is preferred;
        this exists for running the worker as its own process if desired."""
        from app.scheduler import ingest_cycle

        app_obj = current_app._get_current_object()
        click.echo(f"[scheduler] starting; interval={interval}s score={score}")
        while True:
            try:
                ingest_cycle(
                    app_obj, per_source=per_source, score=score, score_limit=score_limit
                )
            except Exception as exc:  # noqa: BLE001
                click.echo(f"[scheduler] run failed: {exc}")
            time.sleep(interval)

    @app.cli.command("monitor")
    @click.option("--interval", default=2.0, help="Refresh seconds.")
    def monitor(interval: float):
        """Live dashboard: CPU, memory, disk, network, visits, DB. Ctrl-C to exit."""
        import time
        from datetime import datetime, timezone

        try:
            import psutil
        except ImportError:
            click.echo("psutil is not installed (pip install psutil).")
            return
        from sqlalchemy import text

        def bar(pct: float, width: int = 26) -> str:
            filled = int(round(pct / 100 * width))
            return "[" + "#" * filled + "-" * (width - filled) + f"] {pct:5.1f}%"

        def fmt(n: float) -> str:
            for unit in ("B", "KB", "MB", "GB", "TB"):
                if n < 1024:
                    return f"{n:6.1f} {unit}"
                n /= 1024
            return f"{n:6.1f} PB"

        def db_size() -> int:
            if db.engine.dialect.name == "postgresql":
                return int(
                    db.session.execute(
                        text("SELECT pg_database_size(current_database())")
                    ).scalar()
                    or 0
                )
            uri = app.config["SQLALCHEMY_DATABASE_URI"]
            if uri.startswith("sqlite:///"):
                import os

                path = uri.replace("sqlite:///", "")
                return os.path.getsize(path) if os.path.exists(path) else 0
            return 0

        psutil.cpu_percent(interval=None)  # prime (first call returns 0)
        prev_net = psutil.net_io_counters()
        prev_t = time.monotonic()
        click.echo("Starting monitor… Ctrl-C to exit.")
        try:
            while True:
                time.sleep(interval)
                cpu = psutil.cpu_percent(interval=None)
                mem = psutil.virtual_memory()
                disk = psutil.disk_usage("/")
                net = psutil.net_io_counters()
                now_t = time.monotonic()
                dt = max(now_t - prev_t, 1e-6)
                up = (net.bytes_sent - prev_net.bytes_sent) / dt
                down = (net.bytes_recv - prev_net.bytes_recv) / dt
                prev_net, prev_t = net, now_t

                total_visits = Visit.query.count()
                midnight = datetime.now(timezone.utc).replace(
                    hour=0, minute=0, second=0, microsecond=0
                )
                today_visits = Visit.query.filter(Visit.created_at >= midnight).count()

                click.clear()
                stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                click.echo(f"VentureScope monitor   {stamp}   (refresh {interval}s, Ctrl-C to exit)\n")
                click.echo(f"  CPU      {bar(cpu)}")
                click.echo(f"  Memory   {bar(mem.percent)}   {fmt(mem.used)} / {fmt(mem.total)}")
                click.echo(f"  Disk     {bar(disk.percent)}   {fmt(disk.used)} / {fmt(disk.total)}")
                click.echo(
                    f"  Network  up {fmt(up)}/s  down {fmt(down)}/s"
                    f"   (total up {fmt(net.bytes_sent)}  down {fmt(net.bytes_recv)})"
                )
                click.echo("")
                click.echo(f"  Site visits   total {total_visits:<8} today {today_visits}")
                click.echo(
                    f"  Database      size {fmt(db_size())}"
                    f"   startups {Startup.query.count()}"
                    f"  users {User.query.count()}"
                    f"  scores {Score.query.count()}"
                    f"  visits {total_visits}"
                )
        except KeyboardInterrupt:
            click.echo("\nStopped.")

    def _score(limit: int, include_scored: bool) -> None:
        query = Startup.query
        if not include_scored:
            query = query.filter_by(status=StartupStatus.PENDING)
        startups = query.limit(limit).all()
        click.echo(f"Scoring {len(startups)} startups...")
        for startup in startups:
            name = startup.name[:50]
            try:
                score_startup(startup)
                click.echo(f"  ✓ {name} -> {startup.overall_score}")
            except Exception as exc:  # noqa: BLE001
                # Roll back the (possibly broken) transaction first so the
                # FAILED-mark commit doesn't cascade a PendingRollbackError.
                db.session.rollback()
                try:
                    fresh = db.session.get(Startup, startup.id)
                    if fresh is not None:
                        fresh.status = StartupStatus.FAILED
                        db.session.commit()
                except Exception:  # noqa: BLE001
                    db.session.rollback()
                click.echo(f"  ✗ {name}: {exc}")
