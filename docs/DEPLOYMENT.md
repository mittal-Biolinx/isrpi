# Deployment (for a technical helper)

## Components
| Service | Image / code | Port | Notes |
|---|---|---|---|
| db | postgres:17 | internal | volume `pgdata` |
| api | backend/Dockerfile (FastAPI, uvicorn) | internal 8000 | seeds reference data on every start (idempotent); creates first admin from env |
| worker | same image, `python -m app.worker` | none | DB-backed job queue; runs queued crawls and due schedules |
| web | frontend/Dockerfile (Next.js standalone) | 3000 | proxies `/api/*` to `api:8000` (fixed at build time via `ISRIP_API_INTERNAL_URL`) |

Snapshots of fetched pages (gzip, by SHA-256) live in volume `snapshots`.

## Single server (pilot)
1. Ubuntu 24.04, 8 GB RAM / 2 vCPU (Lightsail Mumbai ~US$44/mo), Docker Engine + compose plugin.
2. `git clone` the repo, `cp .env.example .env`, set every value marked CHANGE. Generate secrets with `openssl rand -hex 32`.
3. `docker compose up -d --build`.
4. Put a reverse proxy with TLS in front of port 3000 (Caddy: `research.example.com { reverse_proxy localhost:3000 }`) and close port 3000 in the firewall.
5. Set `ISRIP_CORS_ORIGINS` to the public origin.
6. Backups: nightly `docker compose exec -T db pg_dump -U isrip isrip | gzip > backup-$(date +%F).sql.gz`, copied off the server. Also back up the `snapshots` volume (it is the source evidence).

## Environment variables
See `.env.example`. Full list (backend/app/config.py): `ISRIP_DATABASE_URL`, `ISRIP_SECRET_KEY`, `ISRIP_TOKEN_MINUTES`, `ISRIP_CORS_ORIGINS`, `ISRIP_USER_AGENT`, `ISRIP_CRAWL_DELAY` (min 5 s per host enforced), `ISRIP_CRAWL_TIMEOUT`, `ISRIP_CRAWL_MAX_PAGES`, `ISRIP_CRAWL_MAX_BYTES`, `ISRIP_SNAPSHOT_DIR`, `ISRIP_SEED_DIR`, `ANTHROPIC_API_KEY`, `ISRIP_LLM_MODEL`, `ISRIP_LLM_ENABLED`, `ISRIP_EXPORT_ROW_LIMIT`, `ISRIP_ADMIN_EMAIL`, `ISRIP_ADMIN_PASSWORD`, `POSTGRES_PASSWORD`.

## Running without Docker (development)
```
cd backend && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
python -m app.seed.loader            # SQLite at ./isrip.db by default
uvicorn app.main:app --reload --port 8000
python -m app.worker                 # second terminal
cd ../frontend && npm ci && npm run dev   # http://localhost:3000
```
Tests: `cd backend && python -m pytest -q tests/` (uses a local fictional test website; no internet needed). Run them against PostgreSQL too, as Docker uses it: set `ISRIP_TEST_DATABASE_URL=postgresql+psycopg://user:pw@host:5432/db` (a throwaway database: tables are dropped).

## Scaling (Stage 4)
- Several workers: replace the DB queue with Celery + Redis; keep per-host politeness in a shared Redis lock.
- Search: add PostgreSQL full-text indexes (`tsvector`) on researcher name/interests, or OpenSearch past ~1M records.
- Managed Postgres with point-in-time recovery once data is in production use.
