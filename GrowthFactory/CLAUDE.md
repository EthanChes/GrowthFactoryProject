# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

GrowthFactory ingests startups from Hacker News (and manual entry), scores each
against a configurable rubric using the Claude API, and serves a dashboard for
saving, searching, sorting, and enriching them (related GitHub repos, similar
startups). React + TypeScript frontend, Flask + SQLAlchemy backend.

## Commands

All backend commands run from `backend/` with the venv active; all frontend
commands from `frontend/`.

### Backend
```bash
python -m venv .venv && source .venv/Scripts/activate   # Windows Git Bash; use bin/activate on macOS/Linux
pip install -r requirements.txt

flask --app wsgi db-init            # create tables + seed scoring criteria (idempotent)
flask --app wsgi ingest-hn --limit 50   # pull Show HN launches (newest first)
flask --app wsgi score-pending --limit 25   # LLM-score all PENDING startups
flask --app wsgi run-scheduler --interval 86400   # loop: ingest every 24h (Docker scheduler service)
flask --app wsgi monitor --interval 2   # live dashboard: CPU/mem/disk/network, visits, DB usage
flask --app wsgi run --debug        # dev server on :5000

pytest                              # full suite (offline — Anthropic is mocked)
pytest tests/test_scoring.py::test_score_startup_persists_scores_and_overall  # single test
```

### Frontend
```bash
npm install
npm run dev        # Vite dev server on :5173, proxies /api -> :5000
npm run build      # tsc -b && vite build
npm run lint       # tsc --noEmit (type-check only; no ESLint configured yet)
```

A `.env` is required in **both** `backend/` and `frontend/` — copy each
`.env.example`. The backend needs a real `ANTHROPIC_API_KEY` for any scoring
command; everything else runs without it.

## Architecture

### Two-step pipeline: ingest → score
Ingestion and scoring are **deliberately separate**. `ingest-hn` is fast and
free (HN Firebase API + a single-page homepage crawl) and writes startups with
`status=PENDING`. `score-pending` is the only step that calls the paid Claude
API and flips rows to `SCORED` (or `FAILED`). When adding ingestion sources,
follow this split — write PENDING rows, never score inline.

### Scoring engine (`app/scoring/`) — the heart of the system
`engine.score_startup()` builds a JSON Schema **from the active `Criterion`
rows** and passes it via `output_config.format`, so Claude returns exactly one
`{value, rationale}` per criterion — no parsing guesswork. The overall score is
the weighted mean computed **in Python**, not by the model, so weighting stays
deterministic and auditable. Model/thinking settings (`claude-opus-4-8`,
adaptive thinking, `effort: high`) live in one place: `engine.score_startup`.

The `thinking` and `output_config` params are sent via the SDK's `extra_body`
rather than as typed kwargs, so the call works regardless of how new the pinned
`anthropic` package is (the structured-output params postdate older SDK
releases). If you bump `anthropic` and want typed kwargs, move them out of
`extra_body` — but `extra_body` is the safe default.

Key invariant: **every score is 0-100 where higher is always better**,
including `risk` (a high risk score means LOW risk). This keeps sort direction
uniform across all criteria in the dashboard. Don't break it.

### Criteria are data, not code
The rubric lives in the `criteria` table, seeded from
`app/scoring/criteria.py::DEFAULT_CRITERIA`. The scoring schema, the overall-
score weighting, the dashboard's sort dropdown, and each card's score badges
are **all derived from these rows**. Add or change a criterion by editing
`DEFAULT_CRITERIA` (and re-running `db-init`) or inserting rows — never by
adding columns. A new criterion automatically appears as a score, a sort
option, and a filter.

### SQL-only persistence with a JSON escape hatch
There is no MongoDB despite the original brief — the design uses SQL only
(SQLite by default, Postgres via `docker-compose.yml`). Structured, queryable
data lives in real tables (`startups`, `scores`, `criteria`, `users`,
`saved_startups`); evolving/unstructured data (crawled homepage text, HN
payload, cached GitHub repos, similarity cache) lives in `Startup.raw_data`
(a JSON column). Reach for `raw_data` for new ad-hoc fields; promote a field to
a real column only when you need to query/sort by it.

Scores are stored as **one row per (startup, criterion)** rather than JSON
specifically so the list endpoint can sort/filter by a single criterion in SQL
(see `api/startups.py::list_startups` — it joins `Score` when `sort` is a
criterion key, and reads the denormalized `Startup.overall_score` otherwise).

### Backend layout
- `app/__init__.py` — thin app factory (config, db, CORS, blueprints, CLI). No feature logic here.
- `app/models/` — one model per file; `models/__init__.py` must import each so `create_all` sees it.
- `app/api/` — blueprints mounted under `/api/*` by `api/__init__.py::register_blueprints`.
- `app/ingestion/` — `hackernews.py` (queries HN's Algolia `search_by_date` filtered to **Show HN** launches, newest first; upserts PENDING rows) + `crawler.py` (homepage excerpts; failures return None, never raise).
- `app/cli.py::run-scheduler` — long-running loop that re-ingests every `--interval` seconds (default 24h), prioritizing new launches. Runs as the `scheduler` service in `docker-compose.yml` (same image as backend, different command). Pass `--score` to also LLM-score after each ingest (costs API tokens; off by default).
- `app/scoring/` — `engine.py` (LLM call) + `criteria.py` (defaults + seed).
- `app/services/` — `github.py` (repo search, caches into `raw_data`) + `similar.py` (SQL keyword/score heuristic; swap for embeddings later).
- `app/cli.py` — `db-init`, `ingest-hn`, `score-pending`.

### Auth: email/password + verification + cookie session
`api/auth.py` implements the full flow: `signup` (creates an unverified user,
emails a signed verification link), `verify` (marks the user verified), `login`
(sets the Flask signed-session cookie), `logout`, `me`. Login is blocked until
the email is verified. `current_user()` resolves identity from the session
cookie and is the single choke point every protected route uses.

Verification tokens are signed+expiring (`itsdangerous`), so there's no token
column. Passwords are hashed with werkzeug. **Email sending** lives in
`services/email.py`: if `SMTP_HOST` is set it sends via STARTTLS, otherwise it
logs the link to the backend console **and** the signup response returns it as
`dev_verify_url` so signup is testable without mail infra. Configure real email
with the `SMTP_*` / `MAIL_FROM` env vars; set `APP_PUBLIC_URL` to the frontend's
public origin so the emailed link points at the right host.

Cookie/CORS notes: `SESSION_COOKIE_SAMESITE=Lax` works because frontend and API
are same-site (both `localhost` in dev; same origin behind nginx in Docker). The
frontend sends `credentials: "include"` on every request (`src/api/client.ts`)
and CORS uses an explicit origin (`supports_credentials=True`). For HTTPS set
`SESSION_COOKIE_SECURE=1`.

### Frontend layout
- `src/api/client.ts` — the **only** place that talks to the backend; sends `credentials: "include"` so the session cookie rides along. Typed against `src/types.ts`, which mirrors the backend `to_dict()` shapes — keep them in sync.
- `src/auth/AuthContext.tsx` — loads the current user via `/api/auth/me` on mount and exposes `login`/`logout`. `App.tsx` wraps protected routes in `RequireAuth` (redirects to `/login`).
- `src/pages/` — `Dashboard`, `SavedPage`, `StartupDetail` (all behind auth) + `LoginPage`, `SignupPage`, `VerifyPage` (public). `VerifyPage` handles the `/verify?token=…` link.
- `src/components/` — `StartupCard`, `ScoreBadge` (color thresholds: ≥75 green, ≥50 amber, else red), `SearchControls`.
- Sort options and score badges are generated from the `/api/startups/criteria` response, so the UI tracks backend criteria automatically.

### Testing approach
`pytest` runs fully offline: `tests/conftest.py` uses in-memory SQLite with
seeded criteria, and `tests/test_scoring.py` monkeypatches
`app.scoring.engine._client` to return a stub message instead of calling
Anthropic. Follow that pattern for any test that would otherwise hit the API —
never call the live API in tests.
