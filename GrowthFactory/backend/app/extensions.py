"""Shared extension instances, created here to avoid circular imports.

Anything that needs the SQLAlchemy handle imports `db` from this module; the
app factory in ``app/__init__.py`` is the only place that calls ``db.init_app``.
"""
from __future__ import annotations

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
