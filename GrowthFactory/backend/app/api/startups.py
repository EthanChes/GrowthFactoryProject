"""Startup listing, search, sort, detail, and enrichment endpoints."""
from __future__ import annotations

from flask import Blueprint, jsonify, request
from sqlalchemy import func
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models import Criterion, Score, Startup, StartupStatus
from app.scoring import score_startup
from app.services import find_repos, find_similar

bp = Blueprint("startups", __name__)


@bp.get("/criteria")
def list_criteria():
    """Active criteria — the frontend uses these to build sort/filter controls."""
    rows = Criterion.query.filter_by(active=True).order_by(Criterion.key).all()
    return jsonify([c.to_dict() for c in rows])


@bp.get("")
def list_startups():
    """List startups with full-text search, criterion sort, and min-score filter.

    Query params:
      q        - substring match on name/description
      sort     - "overall" (default), "random" (shuffle), or a criterion key
      order    - "desc" (default) or "asc"
      status   - filter by status (pending|scored|failed)
      min_score- only include startups whose chosen sort dimension >= this value
      limit    - default 12, max 100 (page size)
      offset   - skip N rows (for "load more" pagination)
    """
    q = request.args.get("q", "").strip()
    sort = request.args.get("sort", "overall")
    order = request.args.get("order", "desc")
    status = request.args.get("status")
    min_score = request.args.get("min_score", type=float)
    limit = min(request.args.get("limit", default=12, type=int), 100)
    offset = max(request.args.get("offset", default=0, type=int), 0)

    # Eager-load scores in one query instead of N+1 lazy loads per startup —
    # this is the main fix for slow dashboard loads against a remote DB.
    query = Startup.query.options(selectinload(Startup.scores))
    if q:
        like = f"%{q}%"
        query = query.filter(
            db.or_(Startup.name.ilike(like), Startup.description.ilike(like))
        )
    if status:
        query = query.filter(Startup.status == StartupStatus(status))

    if sort == "random":
        # Shuffle for idea-fetching: surfaces startups buried at the bottom of
        # the ranked list. Each request reshuffles (works on Postgres + SQLite).
        if min_score is not None:
            query = query.filter(Startup.overall_score >= min_score)
        query = query.order_by(func.random())
    elif sort == "fetched":
        # Sort by fetch batch (coarse time of fetch); newest fetch first by
        # default. Tie-break by id so ordering is stable within a batch.
        if min_score is not None:
            query = query.filter(Startup.overall_score >= min_score)
        col = Startup.fetch_number
        primary = col.desc() if order == "desc" else col.asc()
        query = query.order_by(primary, Startup.id.desc())
    elif sort == "overall":
        col = Startup.overall_score
        if min_score is not None:
            query = query.filter(Startup.overall_score >= min_score)
        # Unscored startups (overall_score IS NULL) always sort to the bottom —
        # Postgres otherwise puts NULLs first on a DESC order.
        primary = col.desc() if order == "desc" else col.asc()
        query = query.order_by(primary.nullslast(), Startup.id.desc())
    else:
        # Sort/filter by a single criterion: join the matching Score rows.
        query = query.join(Score).filter(Score.criterion == sort)
        if min_score is not None:
            query = query.filter(Score.value >= min_score)
        col = Score.value
        query = query.order_by(col.desc() if order == "desc" else col.asc())

    startups = query.offset(offset).limit(limit).all()
    return jsonify([s.to_dict() for s in startups])


@bp.get("/<int:startup_id>")
def get_startup(startup_id: int):
    startup = db.get_or_404(Startup, startup_id)
    return jsonify(startup.to_dict())


@bp.post("")
def create_startup():
    """Manually add a startup (e.g. one not surfaced by ingestion)."""
    data = request.get_json(force=True) or {}
    if not data.get("name"):
        return jsonify({"error": "name is required"}), 400
    startup = Startup(
        name=data["name"],
        url=data.get("url"),
        description=data.get("description"),
        source="manual",
        status=StartupStatus.PENDING,
        raw_data={},
    )
    db.session.add(startup)
    db.session.commit()
    return jsonify(startup.to_dict()), 201


@bp.post("/<int:startup_id>/score")
def rescore(startup_id: int):
    """Run (or re-run) LLM scoring for a single startup synchronously."""
    startup = db.get_or_404(Startup, startup_id)
    try:
        score_startup(startup)
    except Exception as exc:  # noqa: BLE001 - surface engine/API errors to client
        startup.status = StartupStatus.FAILED
        db.session.commit()
        return jsonify({"error": str(exc)}), 502
    return jsonify(startup.to_dict())


@bp.get("/<int:startup_id>/repos")
def repos(startup_id: int):
    """Find and cache related GitHub repos."""
    startup = db.get_or_404(Startup, startup_id)
    return jsonify(find_repos(startup))


@bp.get("/<int:startup_id>/similar")
def similar(startup_id: int):
    """Find similar startups already in the database."""
    startup = db.get_or_404(Startup, startup_id)
    return jsonify(find_similar(startup))
