# Conference-Specific AI Research Engine — MVP Plan

## Product boundary

This is a standalone research service. The existing Speaker Application Tracker remains the source of truth for conference records, talk portfolio, CFP state, deadlines, and application workflow. This project will not implement conference CRUD, discovery, calendars, CFP tracking, submissions, registrations, or dashboards.

## Existing tracker integration

- Read the tracker’s merged `SEED_OPPORTUNITIES` and `SEED_TALKS` through a read-only Node adapter, or accept its version-5 JSON backup.
- Preserve `Opportunity.id` as `opportunity_id`; use normalized `sourceUrl` only as a secondary identity key.
- Treat tracker-derived topics, audience, dates, locations, and source scores as hints until verified by research evidence.
- Emit a full `cre-report/1` report plus a lossy `tracker-v1` projection compatible with `conference-research.js`.
- Never write application state or research directly into the tracker during the MVP.

## MVP research flow

1. Import an existing tracker snapshot.
2. Select one existing opportunity.
3. Collect prior-program evidence and extract structured sessions.
4. Normalize session and current-signal topics against a versioned taxonomy.
5. Calculate historical shares, topic evolution, gap scores, recommendation scores, and rank order deterministically.
6. Require resolvable evidence for every session, gap, recommendation, and factual claim.
7. Return 10–20 recommendations when evidence is sufficient; otherwise return `insufficient_evidence` without padding.
8. Export both the complete report and a tracker-compatible record.

## Deterministic versus model responsibilities

Deterministic code owns validation, identity, hashing, storage, deduplication, counts, trend calculations, scoring, ranking, confidence, and output validation. Provider interfaces may use models for session extraction, taxonomy labeling, and prose drafting only. Generated prose cannot change scores or cite evidence outside its supplied context.

## Initial architecture

- `cre/api`: FastAPI endpoints and RFC 7807 errors.
- `cre/domain`: Pydantic contracts and pure analysis/scoring functions.
- `cre/provenance`: evidence identifiers and hard validation gates.
- `cre/adapters`: tracker v5 ingestion, read-only Node import, and tracker-v1 export.
- `cre/providers`: fixture-first source/model protocols; live providers follow later.
- `cre/pipeline`: explicit research stages with replayable inputs.
- `tests`: unit, API contract, golden, and fixture tests; no live network.

SQLite, background workers, external live-source connectors, Qdrant, and model-provider configuration are post-tracer-bullet additions. The domain contracts deliberately leave seams for them without making them required for the deterministic local MVP.

## API tracer bullet

- `POST /v1/tracker-snapshots`: ingest tracker backup v5; idempotent by canonical SHA-256.
- `GET /v1/tracker-snapshots/{snapshot_id}/conferences`: list imported conferences.
- `POST /v1/research-runs`: synchronously execute the deterministic fixture pipeline in the first slice while preserving run resources.
- `GET /v1/research-runs/{run_id}` and `/report`.
- `GET /healthz`.

## Quality gates

- Strict test-first RED → GREEN cycles for every behavior.
- Every evidence excerpt must occur verbatim after whitespace normalization in its stored source snapshot.
- Scores use integer basis points and explicit tie-breakers.
- Same input, versions, provider profile, and `as_of` produce byte-stable report data.
- The original tracker’s test suite must remain green and its working tree unchanged.
- No test opens a real network socket.

## Implementation order

1. Tracker ingest and conference listing.
2. Evidence model and provenance validator.
3. Topic evolution, gaps, scoring, and stable ranking.
4. Fixture-backed end-to-end report and tracker-v1 adapter.
5. FastAPI smoke verification, lint/type checks, and tracker regression verification.
6. Next phase: live historical collectors, current intelligence providers, persistent run storage, and background workers.
