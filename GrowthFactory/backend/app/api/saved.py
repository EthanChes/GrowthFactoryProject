"""Per-user saved startups."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.api.auth import current_user
from app.extensions import db
from app.models import SavedStartup, Startup

bp = Blueprint("saved", __name__)


def _require_user():
    user = current_user()
    if user is None:
        return None, (jsonify({"error": "missing X-User-Email header"}), 401)
    return user, None


@bp.get("")
def list_saved():
    user, err = _require_user()
    if err:
        return err
    rows = SavedStartup.query.filter_by(user_id=user.id).all()
    return jsonify(
        [
            {**row.startup.to_dict(), "notes": row.notes, "saved_id": row.id}
            for row in rows
        ]
    )


@bp.post("")
def save_startup():
    user, err = _require_user()
    if err:
        return err
    data = request.get_json(force=True) or {}
    startup_id = data.get("startup_id")
    startup = db.get_or_404(Startup, startup_id)

    existing = SavedStartup.query.filter_by(
        user_id=user.id, startup_id=startup.id
    ).first()
    if existing:
        existing.notes = data.get("notes", existing.notes)
        db.session.commit()
        return jsonify({"saved_id": existing.id}), 200

    row = SavedStartup(user_id=user.id, startup_id=startup.id, notes=data.get("notes"))
    db.session.add(row)
    db.session.commit()
    return jsonify({"saved_id": row.id}), 201


@bp.delete("/<int:startup_id>")
def unsave_startup(startup_id: int):
    user, err = _require_user()
    if err:
        return err
    row = SavedStartup.query.filter_by(
        user_id=user.id, startup_id=startup_id
    ).first()
    if row:
        db.session.delete(row)
        db.session.commit()
    return "", 204
