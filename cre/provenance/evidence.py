from __future__ import annotations

import hashlib
import re
from typing import Literal

from pydantic import BaseModel, Field

EvidenceKind = Literal[
    "exact-prior-edition",
    "related-organizer-evidence",
    "current-program-evidence",
    "trend-signal",
    "tracker-record",
]
ClaimType = Literal["history", "trend", "gap", "fit"]


class ProvenanceError(ValueError):
    pass


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class Evidence(BaseModel):
    evidence_id: str
    kind: EvidenceKind
    source_url: str
    retrieved_at: str
    content_sha256: str
    snapshot_text: str
    excerpt: str

    @classmethod
    def from_snapshot(
        cls,
        *,
        kind: EvidenceKind,
        source_url: str,
        snapshot_text: str,
        excerpt: str,
        retrieved_at: str,
    ) -> Evidence:
        normalised_snapshot = _normalise(snapshot_text)
        normalised_excerpt = _normalise(excerpt)
        if not normalised_excerpt or normalised_excerpt not in normalised_snapshot:
            raise ProvenanceError("evidence excerpt must be a verbatim snapshot substring")
        content_sha256 = hashlib.sha256(snapshot_text.encode("utf-8")).hexdigest()
        identity = f"{source_url}\n{content_sha256}".encode()
        evidence_id = f"ev_{hashlib.sha256(identity).hexdigest()[:12]}"
        return cls(
            evidence_id=evidence_id,
            kind=kind,
            source_url=source_url,
            retrieved_at=retrieved_at,
            content_sha256=content_sha256,
            snapshot_text=snapshot_text,
            excerpt=normalised_excerpt,
        )


class Claim(BaseModel):
    claim_id: str
    text: str = Field(min_length=1)
    type: ClaimType
    evidence_ids: list[str] = Field(min_length=1)


def claim(text: str, claim_type: ClaimType, evidence_ids: list[str]) -> Claim:
    if not evidence_ids:
        raise ProvenanceError("claim requires at least one evidence reference")
    identity = f"{claim_type}\n{text}\n{'|'.join(sorted(evidence_ids))}".encode()
    return Claim(
        claim_id=f"cl_{hashlib.sha256(identity).hexdigest()[:12]}",
        text=text,
        type=claim_type,
        evidence_ids=evidence_ids,
    )


def validate_claims(claims: list[Claim], evidence: list[Evidence]) -> None:
    known = {item.evidence_id for item in evidence}
    for item in claims:
        unknown = set(item.evidence_ids) - known
        if unknown:
            raise ProvenanceError(
                f"claim {item.claim_id} references unknown evidence: {sorted(unknown)}"
            )
