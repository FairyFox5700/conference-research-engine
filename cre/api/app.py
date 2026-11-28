from __future__ import annotations

import hashlib
import json
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware

from cre.domain.models import (
    ConferenceSummary,
    LiveResearchRequest,
    ResearchRunRequest,
    ResearchRunResponse,
    RunRecord,
    SnapshotCounts,
    SnapshotRequest,
    SnapshotResponse,
)
from cre.live_pipeline import build_live_report
from cre.pipeline import build_fixture_report, tracker_projection
from cre.store import SnapshotStore

app = FastAPI(title="Conference-Specific AI Research Engine", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://fairyfox5700.github.io",
        "http://localhost:4177",
        "http://127.0.0.1:4177",
    ],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)
store = SnapshotStore()
runs: dict[str, RunRecord] = {}


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "Conference-Specific AI Research Engine",
        "version": app.version,
        "status": "live-public",
        "docs": "/docs",
        "health": "/healthz",
    }


@app.get("/healthz")
def health() -> dict[str, object]:
    return {"ok": True, "version": app.version}


@app.post("/v1/live-research")
def create_live_research(request: LiveResearchRequest, response: Response) -> dict[str, Any]:
    report = build_live_report(request)
    response.headers["Cache-Control"] = "public, s-maxage=3600, stale-while-revalidate=86400"
    return report


@app.post("/v1/tracker-snapshots", response_model=SnapshotResponse)
def create_snapshot(request: SnapshotRequest, response: Response) -> SnapshotResponse:
    record, created = store.put(request.payload)
    response.status_code = 201 if created else 200
    dismissed = set(record.payload.dismissedIds)
    count = sum(item.id not in dismissed for item in record.payload.opportunities)
    return SnapshotResponse(
        snapshot_id=record.snapshot_id,
        content_sha256=record.content_sha256,
        counts=SnapshotCounts(opportunities=count, talks=len(record.payload.talks)),
    )


@app.get(
    "/v1/tracker-snapshots/{snapshot_id}/conferences",
    response_model=list[ConferenceSummary],
)
def list_conferences(snapshot_id: str) -> list[ConferenceSummary]:
    record = store.get(snapshot_id)
    if record is None:
        raise HTTPException(status_code=404, detail="snapshot_not_found")
    dismissed = set(record.payload.dismissedIds)
    return [
        ConferenceSummary(
            opportunity_id=item.id,
            name=item.name,
            eventDate=item.eventDate,
            deadlineDate=item.deadlineDate,
            sourceUrl=item.sourceUrl,
        )
        for item in record.payload.opportunities
        if item.id not in dismissed
    ]


@app.post("/v1/research-runs", response_model=ResearchRunResponse, status_code=201)
def create_research_run(request: ResearchRunRequest, response: Response) -> ResearchRunResponse:
    snapshot = store.get(request.snapshot_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="snapshot_not_found")
    opportunity = next(
        (item for item in snapshot.payload.opportunities if item.id == request.opportunity_id),
        None,
    )
    if opportunity is None or opportunity.id in set(snapshot.payload.dismissedIds):
        raise HTTPException(status_code=404, detail="opportunity_not_found")
    if request.options.provider_profile == "fixture" and opportunity.id != "azureday-poland-2027":
        raise HTTPException(status_code=422, detail="fixture_not_available_for_conference")

    identity = json.dumps(
        {
            "snapshot": snapshot.content_sha256,
            "request": request.model_dump(mode="json"),
            "schema": "1",
            "scoring": "weights-v1",
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    run_id = f"run_{hashlib.sha256(identity).hexdigest()[:12]}"
    existing = runs.get(run_id)
    if existing is not None:
        response.status_code = 200
        return ResearchRunResponse(
            run_id=existing.run_id, status=existing.status, stage=existing.stage
        )

    report = build_fixture_report(request, opportunity, snapshot.payload.talks)
    status = report["status"]
    record = RunRecord(
        run_id=run_id,
        request=request,
        status=status,
        stage="done",
        report=report,
    )
    runs[run_id] = record
    return ResearchRunResponse(run_id=run_id, status=status, stage="done")


@app.get("/v1/research-runs/{run_id}", response_model=ResearchRunResponse)
def get_research_run(run_id: str) -> ResearchRunResponse:
    record = runs.get(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="run_not_found")
    return ResearchRunResponse(run_id=record.run_id, status=record.status, stage=record.stage)


@app.get("/v1/research-runs/{run_id}/report")
def get_research_report(
    run_id: str, report_format: str = Query(default="cre-v1", alias="format")
) -> dict[str, Any]:
    record = runs.get(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="run_not_found")
    if report_format == "cre-v1":
        return record.report
    if report_format == "tracker-v1":
        return tracker_projection(record.report)
    raise HTTPException(status_code=422, detail="unknown_report_format")
