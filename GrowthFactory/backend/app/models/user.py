"""User account with password auth + email verification.

Login is cookie/session based (see api/auth.py): the signed Flask session
cookie holds the user id. Passwords are hashed with werkzeug; verification uses
a signed, expiring token (itsdangerous), so no token column is needed on the row.
"""
from __future__ import annotations

from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(256), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(512), nullable=False)
    # Users must click the emailed link before they can log in.
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    saved = db.relationship(
        "SavedStartup", back_populates="user", cascade="all, delete-orphan"
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self) -> dict:
        return {"id": self.id, "email": self.email, "is_verified": self.is_verified}
