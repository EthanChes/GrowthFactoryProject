"""Pytest fixtures: an app bound to an in-memory SQLite DB, seeded criteria."""
from __future__ import annotations

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.scoring import seed_criteria


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    ANTHROPIC_API_KEY = "test-key"
    # Pin so tests don't depend on whatever SCORING_MODEL is in a local .env
    # (load_dotenv runs at import). The engine sends thinking+effort for non-Haiku.
    SCORING_MODEL = "claude-opus-4-8"
    # Force the no-SMTP path so signup returns dev_verify_url and never tries to
    # send real email during tests, regardless of SMTP_* in a local .env.
    SMTP_HOST = None
    SMTP_USER = None
    SMTP_PASSWORD = None


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        seed_criteria()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()
