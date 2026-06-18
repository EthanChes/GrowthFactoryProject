"""Join row: a startup a user has saved to their dashboard, with notes."""
from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class SavedStartup(db.Model):
    __tablename__ = "saved_startups"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    startup_id = db.Column(db.Integer, db.ForeignKey("startups.id"), nullable=False)
    notes = db.Column(db.Text)
    created_at = db.Column(
        db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    user = db.relationship("User", back_populates="saved")
    startup = db.relationship("Startup")

    __table_args__ = (
        db.UniqueConstraint("user_id", "startup_id", name="uq_saved_user_startup"),
    )
