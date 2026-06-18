"""LLM scoring engine.

Scores a startup against the active criteria using Claude. We build a JSON
Schema from the criteria rows and pass it via ``output_config.format`` so the
model is constrained to return exactly one numeric score + rationale per
criterion — no parsing guesswork. The overall score is then computed in Python
as the weighted mean, so the weighting stays deterministic and auditable.

Model + thinking choices follow the current Anthropic guidance:
  - model: claude-opus-4-8 (configurable via SCORING_MODEL)
  - adaptive thinking with effort=high for nuanced judgement
  - structured outputs via output_config.format
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import anthropic
from flask import current_app

from app.extensions import db
from app.models import Criterion, Score, Startup, StartupStatus

_SYSTEM_PROMPT = (
    "You are an experienced early-stage startup analyst. You score startups "
    "against a fixed rubric using only the evidence provided. Be calibrated and "
    "skeptical: reserve scores above 80 for genuinely strong signals, and when "
    "evidence is thin, score toward the middle and say so in the rationale. "
    "Every score is 0-100 where HIGHER IS BETTER for every criterion — including "
    "risk, where a high score means LOW risk."
)


def _client() -> anthropic.Anthropic:
    # Reads ANTHROPIC_API_KEY from config/env. Constructed per call so tests can
    # monkeypatch; the SDK client is cheap to create.
    return anthropic.Anthropic(api_key=current_app.config.get("ANTHROPIC_API_KEY"))


def _build_schema(criteria: list[Criterion]) -> dict:
    """JSON Schema constraining the model output to a summary + one entry/criterion."""
    properties: dict = {
        # Clean, plain-text dashboard summary (the model rewrites the often
        # HTML-laden source description into one or two sentences).
        "summary": {"type": "string"},
    }
    properties.update(
        {
            c.key: {
                "type": "object",
                "properties": {
                    "value": {"type": "integer"},  # 0-100, enforced via prompt
                    "rationale": {"type": "string"},
                },
                "required": ["value", "rationale"],
                "additionalProperties": False,
            }
            for c in criteria
        }
    )
    return {
        "type": "object",
        "properties": properties,
        "required": ["summary"] + [c.key for c in criteria],
        "additionalProperties": False,
    }


def _build_user_prompt(startup: Startup, criteria: list[Criterion]) -> str:
    raw = startup.raw_data or {}
    rubric = "\n".join(f"- {c.key} ({c.label}): {c.description}" for c in criteria)
    evidence = {
        "name": startup.name,
        "url": startup.url,
        "description": startup.description,
        "hacker_news_points": startup.hn_points,
        "homepage_excerpt": raw.get("homepage_excerpt"),
        "hn_title": raw.get("hn_title"),
    }
    return (
        "Score this startup against the rubric. Also write `summary`: a clean, "
        "plain-text description of what the startup does in 1-2 sentences (no "
        "HTML, no markdown, no 'Show HN' prefix). For each criterion key return "
        "an integer `value` in [0, 100] and a one-sentence `rationale` grounded "
        "in the evidence.\n\n"
        f"RUBRIC:\n{rubric}\n\n"
        f"EVIDENCE (JSON):\n{json.dumps(evidence, indent=2)}"
    )


def score_startup(startup: Startup) -> Startup:
    """Score one startup, persist per-criterion Scores + overall_score.

    Raises on API/parse failure; the caller is responsible for catching and
    marking the startup FAILED (see cli.score_pending).
    """
    criteria = (
        Criterion.query.filter_by(active=True).order_by(Criterion.key).all()
    )
    if not criteria:
        raise RuntimeError("No active criteria; run db-init to seed them.")

    schema = _build_schema(criteria)
    model = current_app.config["SCORING_MODEL"]

    # Structured output works on all current models. Adaptive thinking and the
    # `effort` knob are Opus-4.6+/Sonnet-4.6/Fable features — Haiku (and older)
    # reject them — so gate them by model. Passed via extra_body so the call
    # works regardless of how new the installed anthropic SDK is. See CLAUDE.md.
    output_config: dict = {"format": {"type": "json_schema", "schema": schema}}
    extra_body: dict = {"output_config": output_config}
    if "haiku" not in model:
        output_config["effort"] = "high"
        extra_body["thinking"] = {"type": "adaptive"}

    response = _client().messages.create(
        model=model,
        max_tokens=16000,
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": _build_user_prompt(startup, criteria)}],
        extra_body=extra_body,
    )

    # output_config.format guarantees the first text block is schema-valid JSON.
    text = next(b.text for b in response.content if b.type == "text")
    result = json.loads(text)

    # Replace any prior scores (idempotent re-scoring).
    Score.query.filter_by(startup_id=startup.id).delete()
    weighted_sum = 0.0
    total_weight = 0.0
    for c in criteria:
        entry = result[c.key]
        value = max(0.0, min(100.0, float(entry["value"])))
        db.session.add(
            Score(
                startup_id=startup.id,
                criterion=c.key,
                value=value,
                rationale=entry.get("rationale"),
            )
        )
        weighted_sum += value * c.weight
        total_weight += c.weight

    # Replace the (often HTML-laden) source description with the clean summary.
    summary = (result.get("summary") or "").strip()
    if summary:
        startup.description = summary

    startup.overall_score = round(weighted_sum / total_weight, 1) if total_weight else None
    startup.status = StartupStatus.SCORED
    startup.scored_at = datetime.now(timezone.utc)
    db.session.commit()
    return startup
