"""API smoke tests that don't touch the live Anthropic API.

Scoring is mocked so the suite runs offline. See test_scoring.py for engine
behaviour against a faked Anthropic client.
"""
from __future__ import annotations

from app.extensions import db
from app.models import Startup, StartupStatus


def test_health(client):
    assert client.get("/api/health").get_json() == {"status": "ok"}


def test_visit_logged(client, app):
    from app.models import Visit

    assert client.post("/api/visit").status_code == 204
    with app.app_context():
        assert Visit.query.count() == 1


def test_criteria_seeded(client):
    rows = client.get("/api/startups/criteria").get_json()
    keys = {r["key"] for r in rows}
    assert {"uniqueness", "market", "risk"} <= keys


def test_create_and_list_startup(client):
    resp = client.post("/api/startups", json={"name": "Acme AI", "url": "https://acme.ai"})
    assert resp.status_code == 201
    created = resp.get_json()
    assert created["name"] == "Acme AI"
    assert created["status"] == "pending"

    listed = client.get("/api/startups").get_json()
    assert any(s["id"] == created["id"] for s in listed)


def test_search_and_save_flow(client, app):
    with app.app_context():
        s = Startup(name="Searchable Co", description="vector database", source="manual",
                    status=StartupStatus.SCORED, overall_score=80.0, raw_data={})
        db.session.add(s)
        db.session.commit()
        sid = s.id

    # search by substring
    hits = client.get("/api/startups?q=vector").get_json()
    assert any(h["id"] == sid for h in hits)

    # saving requires being logged in: signup -> verify -> login (cookie persists
    # on the test client across requests).
    signup = client.post(
        "/api/auth/signup",
        json={"email": "echesney@ucsb.edu", "password": "supersecret"},
    )
    assert signup.status_code == 201
    verify_url = signup.get_json()["dev_verify_url"]  # SMTP unset -> link returned
    token = verify_url.split("token=", 1)[1]
    assert client.get(f"/api/auth/verify?token={token}").status_code == 200
    assert client.post(
        "/api/auth/login",
        json={"email": "echesney@ucsb.edu", "password": "supersecret"},
    ).status_code == 200

    assert client.post("/api/saved", json={"startup_id": sid}).status_code == 201
    saved = client.get("/api/saved").get_json()
    assert any(item["id"] == sid for item in saved)


def test_save_requires_auth(client, app):
    with app.app_context():
        s = Startup(name="NoAuth Co", source="manual", status=StartupStatus.PENDING, raw_data={})
        db.session.add(s)
        db.session.commit()
        sid = s.id
    assert client.post("/api/saved", json={"startup_id": sid}).status_code == 401


def test_password_reset_flow(client):
    signup = client.post("/api/auth/signup", json={"email": "r@x.com", "password": "oldpassword1"})
    token = signup.get_json()["dev_verify_url"].split("token=", 1)[1]
    client.get(f"/api/auth/verify?token={token}")  # verifies + logs in
    client.post("/api/auth/logout")

    forgot = client.post("/api/auth/forgot", json={"email": "r@x.com"})
    reset_token = forgot.get_json()["dev_reset_url"].split("token=", 1)[1]
    assert client.post(
        "/api/auth/reset", json={"token": reset_token, "password": "newpassword1"}
    ).status_code == 200

    # token is single-use: the bound hash no longer matches after the change
    assert client.post(
        "/api/auth/reset", json={"token": reset_token, "password": "another123"}
    ).status_code == 400

    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json={"email": "r@x.com", "password": "newpassword1"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "r@x.com", "password": "oldpassword1"}).status_code == 401


def test_forgot_unknown_email_is_generic(client):
    # No account: still 200, no dev_reset_url (doesn't leak existence).
    resp = client.post("/api/auth/forgot", json={"email": "nobody@x.com"})
    assert resp.status_code == 200
    assert "dev_reset_url" not in resp.get_json()


def test_login_blocked_until_verified(client):
    client.post("/api/auth/signup", json={"email": "u@x.com", "password": "password123"})
    # not verified yet
    assert client.post(
        "/api/auth/login", json={"email": "u@x.com", "password": "password123"}
    ).status_code == 403
