"""Default scoring criteria and the reconcile helper.

These are the criteria the dashboard ships with. ``seed_criteria`` (run by
``db-init``) reconciles the table to this list: it adds new criteria, updates
labels/descriptions/weights for existing ones, and deactivates any criterion no
longer in the defaults (e.g. a renamed-away key). Every criterion is scored
0-100 where **higher is always better** — note the framing of "risk" below.

Changing a criterion's KEY (not just its label) means existing Score rows use
the old key; re-score afterward (`flask --app wsgi score-pending --all`).
"""
from __future__ import annotations

from app.extensions import db
from app.models import Criterion

DEFAULT_CRITERIA: list[dict] = [
    {
        "key": "uniqueness",
        "label": "Uniqueness",
        "description": (
            "How novel and differentiated the product/approach is versus "
            "existing solutions. 100 = genuinely novel; 0 = undifferentiated."
        ),
        "weight": 1.5,
    },
    {
        "key": "market",
        "label": "Market",
        "description": (
            "Size and growth of the addressable market and timing. "
            "100 = large, fast-growing, well-timed market; 0 = tiny or shrinking."
        ),
        "weight": 1.5,
    },
    {
        "key": "risk",
        "label": "Risk",
        "description": (
            "Overall execution/technical/regulatory risk, INVERTED so higher is "
            "safer. 100 = low risk; 0 = extremely risky."
        ),
        "weight": 1.0,
    },
    {
        "key": "team",
        "label": "Team",
        "description": (
            "Strength of the founding team given available signals. "
            "100 = exceptional, credible team; 0 = no evidence of capability."
        ),
        "weight": 1.0,
    },
    {
        "key": "momentum",
        "label": "Momentum",
        "description": (
            "Evidence of growth and trajectory: users, revenue, launch velocity, "
            "community/market momentum. 100 = strong accelerating momentum; 0 = none."
        ),
        "weight": 1.0,
    },
    {
        "key": "defensibility",
        "label": "Defensibility",
        "description": (
            "How well the business can defend its position: network effects, data, "
            "IP, switching costs. 100 = strong durable defensibility; 0 = trivially "
            "copyable."
        ),
        "weight": 1.0,
    },
]


def seed_criteria() -> int:
    """Reconcile the criteria table to DEFAULT_CRITERIA. Returns rows added.

    Idempotent: adds missing criteria, refreshes label/description/weight on
    existing ones, and deactivates any active criterion not in the defaults.
    """
    default_keys = {spec["key"] for spec in DEFAULT_CRITERIA}
    added = 0
    for spec in DEFAULT_CRITERIA:
        row = db.session.get(Criterion, spec["key"])
        if row is None:
            db.session.add(Criterion(active=True, **spec))
            added += 1
        else:
            row.label = spec["label"]
            row.description = spec["description"]
            row.weight = spec["weight"]
            row.active = True

    # Deactivate criteria that were renamed/removed (e.g. old traction/moat).
    for row in Criterion.query.all():
        if row.key not in default_keys:
            row.active = False

    db.session.commit()
    return added
