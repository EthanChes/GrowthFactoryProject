"""Engine test with a faked Anthropic client — verifies weighting + persistence.

This is the pattern for running a single scoring test offline: monkeypatch
``app.scoring.engine._client`` to return a stub whose ``messages.create`` yields
a schema-valid JSON text block.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

from app.extensions import db
from app.models import Criterion, Startup, StartupStatus
from app.scoring import engine


def _fake_response(criteria):
    payload = {c.key: {"value": 60, "rationale": "stub"} for c in criteria}
    text_block = SimpleNamespace(type="text", text=json.dumps(payload))
    return SimpleNamespace(content=[text_block])


def test_score_startup_persists_scores_and_overall(app, monkeypatch):
    with app.app_context():
        startup = Startup(name="Stub Co", source="manual",
                          status=StartupStatus.PENDING, raw_data={})
        db.session.add(startup)
        db.session.commit()

        criteria = Criterion.query.filter_by(active=True).all()

        class FakeMessages:
            def create(self, **kwargs):
                # Structured output + adaptive thinking are sent via extra_body
                # (see engine.score_startup) so they survive any SDK version.
                extra = kwargs["extra_body"]
                assert "format" in extra["output_config"]
                assert extra["thinking"]["type"] == "adaptive"
                return _fake_response(criteria)

        monkeypatch.setattr(engine, "_client",
                            lambda: SimpleNamespace(messages=FakeMessages()))

        engine.score_startup(startup)

        assert startup.status == StartupStatus.SCORED
        assert startup.overall_score == 60.0  # all 60 -> weighted mean 60
        assert len(startup.scores) == len(criteria)
