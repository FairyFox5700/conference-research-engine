from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class TrackerOpportunity(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    sourceUrl: str | None = None
    eventDate: str | None = None
    deadlineDate: str | None = None
    topics: list[str] = Field(default_factory=list)
    audience: list[str] = Field(default_factory=list)


class TrackerTalk(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    pitch: str = ""
    stage: str = "Idea"
    topics: list[str] = Field(default_factory=list)
    audience: list[str] = Field(default_factory=list)
    demoReady: bool = False


class TrackerBackup(BaseModel):
    model_config = ConfigDict(extra="allow")

    version: Literal[5]
    opportunities: list[TrackerOpportunity]
    talks: list[TrackerTalk]
    dismissedIds: list[str] = Field(default_factory=list)


class SnapshotRequest(BaseModel):
    source: Literal["backup-json"]
    payload: TrackerBackup


class SnapshotCounts(BaseModel):
    opportunities: int
    talks: int


class SnapshotResponse(BaseModel):
    snapshot_id: str
    content_sha256: str
    counts: SnapshotCounts
    warnings: list[str] = Field(default_factory=list)


class ConferenceSummary(BaseModel):
    opportunity_id: str
    name: str
    eventDate: str | None
    deadlineDate: str | None
    sourceUrl: str | None


class SnapshotRecord(BaseModel):
    snapshot_id: str
    content_sha256: str
    payload: TrackerBackup


class ResearchOptions(BaseModel):
    history_editions: int = Field(default=3, ge=1, le=5)
    max_recommendations: int = Field(default=15, ge=10, le=20)
    as_of: str
    provider_profile: Literal["fixture"] = "fixture"


class LiveResearchOptions(BaseModel):
    as_of: str
    history_editions: int = Field(default=3, ge=1, le=5)
    max_recommendations: int = Field(default=15, ge=10, le=20)


class LiveResearchRequest(BaseModel):
    source: Literal["tracker-ui"]
    opportunity: TrackerOpportunity
    talks: list[TrackerTalk] = Field(default_factory=list, max_length=20)
    options: LiveResearchOptions


class ResearchRunRequest(BaseModel):
    snapshot_id: str
    opportunity_id: str
    options: ResearchOptions


class ResearchRunResponse(BaseModel):
    run_id: str
    status: Literal["succeeded", "insufficient_evidence", "failed"]
    stage: str


class RunRecord(BaseModel):
    run_id: str
    request: ResearchRunRequest
    status: Literal["succeeded", "insufficient_evidence", "failed"]
    stage: str
    report: dict[str, Any]


def canonical_payload(backup: TrackerBackup) -> dict[str, Any]:
    return backup.model_dump(mode="json", by_alias=True, exclude_none=False)
