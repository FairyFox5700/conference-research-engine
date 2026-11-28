import pytest

from cre.provenance.evidence import Evidence, ProvenanceError, claim, validate_claims


def test_evidence_id_is_deterministic_and_excerpt_must_be_in_snapshot() -> None:
    snapshot = "Azure agents need durable state, retries, and observable tool calls."
    first = Evidence.from_snapshot(
        kind="exact-prior-edition",
        source_url="https://example.com/program",
        snapshot_text=snapshot,
        excerpt="durable state, retries",
        retrieved_at="2026-11-28T10:00:00Z",
    )
    second = Evidence.from_snapshot(
        kind="exact-prior-edition",
        source_url="https://example.com/program",
        snapshot_text=snapshot,
        excerpt="durable   state, retries",
        retrieved_at="2026-11-28T10:00:00Z",
    )
    assert first.evidence_id == second.evidence_id
    assert len(first.content_sha256) == 64

    with pytest.raises(ProvenanceError, match="verbatim"):
        Evidence.from_snapshot(
            kind="trend-signal",
            source_url="https://example.com/trend",
            snapshot_text=snapshot,
            excerpt="fabricated benchmark result",
            retrieved_at="2026-11-28T10:00:00Z",
        )


def test_every_claim_must_resolve_to_known_evidence() -> None:
    evidence = Evidence.from_snapshot(
        kind="trend-signal",
        source_url="https://example.com/trend",
        snapshot_text="Agent reliability is a current engineering concern.",
        excerpt="current engineering concern",
        retrieved_at="2026-11-28T10:00:00Z",
    )
    supported = claim("Agent reliability is relevant now.", "trend", [evidence.evidence_id])
    validate_claims([supported], [evidence])

    unsupported = claim("Unsupported", "trend", ["ev_unknown"])
    with pytest.raises(ProvenanceError, match="unknown evidence"):
        validate_claims([unsupported], [evidence])

    with pytest.raises(ProvenanceError, match="at least one evidence"):
        claim("Orphan", "gap", [])
