"""The core entity: a startup discovered via ingestion or added manually."""
from __future__ import annotations

import enum
from datetime import datetime, timezone

from app.extensions import db


class StartupStatus(str, enum.Enum):
    PENDING = "pending"   # ingested, not yet scored
    SCORED = "scored"     # scored by the LLM engine
    FAILED = "failed"     # scoring raised; see logs / re-run score-pending


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Startup(db.Model):
    __tablename__ = "startups"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(256), nullable=False)
    url = db.Column(db.String(1024))
    description = db.Column(db.Text)

    # Provenance. (source, source_id) is unique so re-ingestion is idempotent.
    source = db.Column(db.String(32), nullable=False, default="manual")  # hn | manual
    source_id = db.Column(db.String(128))
    hn_points = db.Column(db.Integer)

    # Flexible bucket for crawled content, HN payload, fetched homepage text,
    # GitHub repos, "similar startups" cache, etc. SQL-only design (see
    # CLAUDE.md) keeps evolving fields here instead of in MongoDB.
    raw_data = db.Column(db.JSON, default=dict)

    # Monotonic "fetch batch" number: everything already in the DB is 0, and
    # each future ingest cycle stamps its new startups with the next integer.
    # Sortable as a coarse "time of fetch" (see Startup.next_fetch_number).
    fetch_number = db.Column(db.Integer, nullable=False, default=0, index=True)

    status = db.Column(
        db.Enum(StartupStatus), nullable=False, default=StartupStatus.PENDING
    )
    # Weighted 0-100 roll-up of the per-criterion scores. Denormalized onto the
    # row so the dashboard can sort by it without a join.
    overall_score = db.Column(db.Float)

    created_at = db.Column(db.DateTime(timezone=True), default=_utcnow)
    scored_at = db.Column(db.DateTime(timezone=True))

    scores = db.relationship(
        "Score", back_populates="startup", cascade="all, delete-orphan"
    )

    __table_args__ = (
        db.UniqueConstraint("source", "source_id", name="uq_startup_source"),
    )

    @classmethod
    def next_fetch_number(cls) -> int:
        """The fetch number for a new ingest cycle: current max + 1 (>= 1)."""
        from sqlalchemy import func

        current = db.session.query(func.max(cls.fetch_number)).scalar() or 0
        return current + 1

    def to_dict(self, include_scores: bool = True) -> dict:
        data = {
            "id": self.id,
            "name": self.name,
            "url": self.url,
            "description": self.description,
            "source": self.source,
            "source_id": self.source_id,
            "hn_points": self.hn_points,
            "status": self.status.value,
            "fetch_number": self.fetch_number,
            "overall_score": self.overall_score,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "scored_at": self.scored_at.isoformat() if self.scored_at else None,
            "github_repos": (self.raw_data or {}).get("github_repos", []),
            "contact": (self.raw_data or {}).get(
                "contact", {"emails": [], "links": {}}
            ),
        }
        if include_scores:
            data["scores"] = {s.criterion: s.to_dict() for s in self.scores}
        return data
