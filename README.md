# Conference-Specific AI Research Engine

A standalone, provenance-first research service that reads conferences and talk profiles from the existing Speaker Application Tracker. It does not duplicate tracker CRUD, CFP workflow, deadlines, calendars, submissions, or dashboards.

## Live deployment

- API documentation: <https://conference-research-engine.vercel.app/docs>
- Health check: <https://conference-research-engine.vercel.app/healthz>
- Speaker Tracker: <https://fairyfox5700.github.io/speaker-application-tracker/>

The hosted MVP uses in-memory snapshot and run storage. It is suitable for the deterministic fixture demonstration, but durable multi-user research runs require the planned PostgreSQL/background-worker phase.

## Implemented tracer bullet

- Tracker v5 JSON snapshot ingestion with canonical hashing and idempotency.
- Read-only Node adapter for the tracker's merged `SEED_OPPORTUNITIES` and `SEED_TALKS`.
- Evidence identifiers, verbatim-excerpt checks, claim resolution, and rejection of orphan citations.
- Deterministic topic classification, gap calculation, six-dimension recommendation scoring, and stable ranking.
- FastAPI research-run endpoints.
- Fixture-backed AzureDay Poland pipeline producing 10 evidence-linked recommendations.
- Complete `cre-report/1` output and a lossy `tracker-v1` projection compatible with the tracker’s current research record shape.

The fixture profile is deliberately labeled as a tracer bullet. It proves the full import → analysis → evidence validation → scoring → report path without pretending to perform live research. Live historical and current-intelligence providers are the next phase.

## Run

```bash
uv sync --dev
uv run uvicorn cre.api.app:app --host 127.0.0.1 --port 4188
```

OpenAPI: <http://127.0.0.1:4188/docs>

## Test and verify

```bash
uv run pytest --cov=cre
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

## Core endpoints

- `GET /healthz`
- `POST /v1/tracker-snapshots`
- `GET /v1/tracker-snapshots/{snapshot_id}/conferences`
- `POST /v1/research-runs`
- `GET /v1/research-runs/{run_id}`
- `GET /v1/research-runs/{run_id}/report?format=cre-v1`
- `GET /v1/research-runs/{run_id}/report?format=tracker-v1`

See `IMPLEMENTATION_PLAN.md` for boundaries, architecture, quality gates, and next phases.
