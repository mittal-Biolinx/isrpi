# ISRIP: India Scientific Research Intelligence Platform

A searchable directory of researchers, PhD scholars, departments and laboratories at Indian research institutions, built only from official public sources with evidence for every record, plus a separate Biolinx commercial-intelligence layer.

- **Run it on your Mac (no programming):** [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md)
- Server deployment and env vars: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
- Blueprint (PRD, architecture, ERD, sources, costs, risks): [docs/BLUEPRINT.md](docs/BLUEPRINT.md)
- What is done and what is pending: [DEVLOG.md](DEVLOG.md)
- Test results: [docs/TEST_REPORT.md](docs/TEST_REPORT.md)
- Zoho CRM design: [docs/ZOHO_INTEGRATION.md](docs/ZOHO_INTEGRATION.md)

Quick start: install Docker Desktop, `cp .env.example .env`, edit it, `docker compose up -d --build`, open http://localhost:3000.

## Ground rules built into the code
- robots.txt is obeyed and read failures mean "do not crawl"; at least 5 s between requests per site; logins, CAPTCHAs and bot protection are never bypassed.
- No invented data: missing fields stay empty; AI output is kept only if the name and email appear on the source page.
- Changes to verified data and people missing from a source go to human review; nothing is silently overwritten, merged or deleted.
- Every dashboard number is a database count.
- No emails or messages are ever sent automatically. Anyone can request correction or removal at `/correction`.
- Directory tables and Biolinx `bx_` tables are separate; non-commercial sources never feed the Biolinx layer.

## Layout
`backend/` FastAPI + SQLAlchemy + crawler + worker + tests · `frontend/` Next.js screens · `data/seed/` pilot institutions and sources · `scripts/` seed and blueprint builders · `docs/`
