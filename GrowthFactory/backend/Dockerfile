FROM python:3.11-slim

WORKDIR /app

# Install deps first so the layer caches across code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000

# Reconcile tables/criteria (idempotent), then serve via gunicorn.
# ENABLE_SCHEDULER=1 is set inline for gunicorn ONLY — so the in-app 24h
# ingest+score scheduler starts in the web server, but NOT in the preceding
# db-init nor in any `docker compose exec ... flask` CLI calls (which don't
# inherit this inline var). Single worker (-w 1) so exactly one scheduler runs.
CMD ["sh", "-c", "flask --app wsgi db-init && ENABLE_SCHEDULER=1 gunicorn -b 0.0.0.0:5000 -w 1 wsgi:app"]
