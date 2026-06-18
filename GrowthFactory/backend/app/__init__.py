"""Application factory.

Usage:
    flask --app wsgi run --debug

The factory wires config, the SQLAlchemy extension, CORS for the frontend, the
API blueprints, and the CLI commands. Keep it thin — feature logic lives in the
api/, ingestion/, scoring/, and services/ packages.
"""
from __future__ import annotations

import logging

from flask import Flask, jsonify
from flask_cors import CORS

from app.config import Config
from app.extensions import db


def create_app(config_object: type = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)

    # Surface app + scheduler INFO logs. Under gunicorn, Flask's app.logger
    # defaults to WARNING, which would hide the scheduler's progress lines —
    # attach gunicorn's handlers and level so they show up in `docker logs`.
    gunicorn_logger = logging.getLogger("gunicorn.error")
    if gunicorn_logger.handlers:
        app.logger.handlers = gunicorn_logger.handlers
        app.logger.setLevel(gunicorn_logger.level or logging.INFO)

    db.init_app(app)
    CORS(app, origins=[app.config["FRONTEND_ORIGIN"]], supports_credentials=True)

    # Import models so their tables register on db.metadata before create_all.
    from app import models  # noqa: F401

    from app.api import register_blueprints
    from app.cli import register_cli

    register_blueprints(app)
    register_cli(app)

    # Start the 24h ingest+score scheduler in-process (web server only — the
    # Docker image sets ENABLE_SCHEDULER for gunicorn, not for CLI commands).
    if app.config["ENABLE_SCHEDULER"]:
        from app.scheduler import start_scheduler

        start_scheduler(app)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.post("/api/visit")
    def record_visit():
        """Log a site visit (one app load). Anonymous or attributed to a user."""
        from app.api.auth import current_user
        from app.models import Visit

        user = current_user()
        db.session.add(Visit(user_id=user.id if user else None))
        db.session.commit()
        return "", 204

    return app
