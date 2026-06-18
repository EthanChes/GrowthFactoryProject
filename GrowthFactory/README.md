# GrowthFactory

A startup-tracking dashboard. GrowthFactory ingests Hacker News and startup
websites, scores each startup against a set of investment criteria using Claude,
and exposes a dashboard where users can save startups, find related GitHub
repos, surface similar startups, and search/sort by criteria (uniqueness,
market, risk, etc.).

## Stack

- **Frontend** — React + TypeScript (Vite)
- **Backend** — Flask + SQLAlchemy (SQL only; JSON columns for flexible fields)
- **Scoring** — Claude (Anthropic API), `claude-opus-4-8`
- **Ingestion** — Hacker News (Firebase API) + lightweight website crawler

## Layout

```
GrowthFactory/
  backend/      Flask API, DB models, ingestion, LLM scoring
  frontend/     React + TS dashboard (Vite)
  docker-compose.yml
```

## Quick start

See `CLAUDE.md` for the full command reference. In short:

```bash
# Backend
cd backend
python -m venv .venv && source .venv/Scripts/activate   # Windows Git Bash
pip install -r requirements.txt
cp .env.example .env                                     # add ANTHROPIC_API_KEY
flask --app wsgi db-init
flask --app wsgi ingest-hn --limit 50
flask --app wsgi score-pending
flask --app wsgi run --debug

# Frontend (separate terminal)
cd frontend
npm install
cp .env.example .env
npm run dev
```
