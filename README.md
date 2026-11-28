# Conference-Specific AI Research Engine

A standalone, provenance-first research service that reads conferences and talk profiles from the existing Speaker Application Tracker. It does not duplicate tracker CRUD, CFP workflow, deadlines, calendars, submissions, or dashboards.

## Live deployment

- API documentation: <https://conference-research-engine.vercel.app/docs>
- Health check: <https://conference-research-engine.vercel.app/healthz>
- Speaker Tracker: <https://fairyfox5700.github.io/speaker-application-tracker/>

The primary `/v1/live-research` endpoint is stateless and works with any conference record from the tracker. It retrieves the public conference page, exposed Sessionize programme data, Hacker News, and arXiv; then returns an evidence-backed report with an explicit coverage grade. Blocked or missing sources become limitations rather than invented facts.

## Implemented

- Tracker v5 JSON snapshot ingestion with canonical hashing and idempotency.
- Read-only Node adapter for the tracker's merged `SEED_OPPORTUNITIES` and `SEED_TALKS`.
- Evidence identifiers, verbatim-excerpt checks, claim resolution, and rejection of orphan citations.
- Deterministic topic classification, gap calculation, six-dimension recommendation scoring, and stable ranking.
- FastAPI research-run endpoints.
- Stateless live-public research for every tracker conference.
- Guarded HTTPS retrieval with blocked social/login hosts and private-address rejection.
- Deterministic multilingual topic taxonomy and curated, explicitly editorial talk templates.
- Honest `full`, `partial`, or `none` coverage grading without padded recommendations.
- Fixture-backed AzureDay Poland pipeline producing 10 evidence-linked recommendations.
- Complete `cre-report/1` output and a lossy `tracker-v1` projection compatible with the tracker’s current research record shape.

The fixture profile remains for deterministic tests. The live-public profile does not use an LLM or invent engagement statistics. Conferences whose organizers do not expose an extractable historical programme receive a partial or insufficient-evidence report.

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
- `POST /v1/live-research` — stateless endpoint used by the Speaker Tracker UI
- `POST /v1/tracker-snapshots`
- `GET /v1/tracker-snapshots/{snapshot_id}/conferences`
- `POST /v1/research-runs`
- `GET /v1/research-runs/{run_id}`
- `GET /v1/research-runs/{run_id}/report?format=cre-v1`
- `GET /v1/research-runs/{run_id}/report?format=tracker-v1`

See `IMPLEMENTATION_PLAN.md` for boundaries, architecture, quality gates, and next phases.
