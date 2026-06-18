"""Per-criterion score for a startup, produced by the LLM scoring engine.

One row per (startup, criterion). Stored as rows rather than JSON so the
dashboard can sort/filter by a single criterion in SQL (see api/startups.py).
"""
from __future__ import annotations

from app.extensions import db


class Score(db.Model):
    __tablename__ = "scores"

    id = db.Column(db.Integer, primary_key=True)
    startup_id = db.Column(
        db.Integer, db.ForeignKey("startups.id"), nullable=False, index=True
    )
    # Matches Criterion.key.
    criterion = db.Column(db.String(64), nullable=False, index=True)
    # 0-100. Higher is better for every criterion, including risk: a high
    # "risk" score means LOW risk. This keeps sort direction uniform.
    value = db.Column(db.Float, nullable=False)
    rationale = db.Column(db.Text)

    startup = db.relationship("Startup", back_populates="scores")

    __table_args__ = (
        db.UniqueConstraint("startup_id", "criterion", name="uq_score_startup_crit"),
    )

    def to_dict(self) -> dict:
        return {
            "criterion": self.criterion,
            "value": self.value,
            "rationale": self.rationale,
        }
