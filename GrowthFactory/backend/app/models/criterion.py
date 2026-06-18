"""Scoring criteria definitions.

The set of criteria is data, not code: the scoring engine reads the active rows
from this table to build the LLM prompt and the structured-output schema, and
the frontend reads them to render sort/filter controls. Edit criteria by
seeding rows (see ``app/scoring/criteria.py``), not by changing column names.
"""
from __future__ import annotations

from app.extensions import db


class Criterion(db.Model):
    __tablename__ = "criteria"

    # Stable machine key, e.g. "uniqueness". Used as the Score.criterion value
    # and as a property name in the LLM output schema.
    key = db.Column(db.String(64), primary_key=True)
    label = db.Column(db.String(128), nullable=False)
    description = db.Column(db.Text, nullable=False)
    # Relative weight in the overall score. Weights are normalized at scoring
    # time, so they need not sum to any particular value.
    weight = db.Column(db.Float, nullable=False, default=1.0)
    active = db.Column(db.Boolean, nullable=False, default=True)

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "description": self.description,
            "weight": self.weight,
            "active": self.active,
        }
