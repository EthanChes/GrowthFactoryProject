"""Site visit log — one row per app load, for total/daily visit metrics.

The frontend pings POST /api/visit once when the app mounts; the monitor
command counts these (total and since-midnight-UTC for "daily").
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class Visit(db.Model):
    __tablename__ = "visits"

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    # Set when the visitor is logged in; null for anonymous loads.
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
