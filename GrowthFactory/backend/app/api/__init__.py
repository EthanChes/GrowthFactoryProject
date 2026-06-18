"""API blueprint registry.

``register_blueprints`` is called by the app factory. Each blueprint is mounted
under ``/api/...``; add new ones here.
"""
from __future__ import annotations

from flask import Flask

from app.api import auth, saved, startups


def register_blueprints(app: Flask) -> None:
    app.register_blueprint(auth.bp, url_prefix="/api/auth")
    app.register_blueprint(startups.bp, url_prefix="/api/startups")
    app.register_blueprint(saved.bp, url_prefix="/api/saved")
