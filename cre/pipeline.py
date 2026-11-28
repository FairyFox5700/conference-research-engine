from __future__ import annotations

import hashlib
import json
from typing import Any

from cre.domain.analysis import (
    RecommendationDimensions,
    TopicHistory,
    classify_topic,
    gap_score_bp,
    rank_recommendations,
    score_recommendation,
)
from cre.domain.models import ResearchRunRequest, TrackerOpportunity, TrackerTalk
from cre.provenance.evidence import Evidence, claim, validate_claims

_HISTORICAL_SESSIONS = [
    {
        "title": "The Future of Deployments: AI-Powered Infrastructure Onboarding on Azure",
        "year": 2026,
        "track": "Azure AI",
        "speaker": "Prior-edition speaker",
        "organization": "Not captured in fixture",
        "format": "Session",
        "technical_level": "Intermediate",
        "technologies": ["Azure", "AI-assisted platform engineering"],
        "topics": ["ai-platform-engineering"],
    },
    {
        "title": "Using Microsoft AutoGen framework to build multiagent AI applications",
        "year": 2026,
        "track": "AI",
        "speaker": "Prior-edition speaker",
        "organization": "Not captured in fixture",
        "format": "Session",
        "technical_level": "Intermediate",
        "technologies": ["Microsoft AutoGen", "Azure"],
        "topics": ["multi-agent-systems"],
    },
    {
        "title": "Entra ID Security as Code: Automating Identity Protection",
        "year": 2026,
        "track": "Security",
        "speaker": "Prior-edition speaker",
        "organization": "Not captured in fixture",
        "format": "Session",
        "technical_level": "Intermediate",
        "technologies": ["Microsoft Entra ID", "Infrastructure as Code"],
        "topics": ["identity-automation"],
    },
]

_CANDIDATES = [
    (
        "agent-reliability",
        "Beyond the Agent Demo: Durable, Recoverable Azure Workflows",
        "Durable execution, retries, idempotency, and recovery for tool-using agents.",
    ),
    (
        "agent-identity",
        "Who Is the Agent? Identity and Least-Privilege Tool Access on Azure",
        "Workload identity, delegated authority, and auditable access for autonomous tools.",
    ),
    (
        "agent-evaluation",
        "The Production Agent Scorecard: Evals Before Release",
        "A practical evaluation harness for quality, safety, and regression control.",
    ),
    (
        "agent-observability",
        "Trace the Decision: OpenTelemetry for Agentic Systems",
        "End-to-end traces that connect prompts, retrieval, tool calls, and business outcomes.",
    ),
    (
        "mcp-security",
        "MCP Threat Modeling for Azure Architects",
        "Threat boundaries, prompt injection containment, and permission design for MCP servers.",
    ),
    (
        "agent-memory",
        "Memory Without Mystery: Designing Stateful Agents on Azure",
        "Short-term state, durable memory, retrieval, privacy, and forgetting policies.",
    ),
    (
        "small-model-routing",
        "Use the Smallest Model That Works: Routing and Cost Control",
        "Task-aware model routing with measurable quality, latency, and cost trade-offs.",
    ),
    (
        "ai-coding-governance",
        "From Vibe Coding to Governed Delivery",
        "Policy, tests, provenance, and review gates for AI-generated production changes.",
    ),
    (
        "data-agents",
        "From Fabric Context to Reliable Action: Governed Data Agents",
        "Semantic grounding and controlled actions across enterprise data workflows.",
    ),
    (
        "human-authority",
        "Human Approval Is an API: Decision Boundaries for Multi-Agent Systems",
        "Explicit pause, approval, rejection, escalation, and resume semantics.",
    ),
]


def _build_evidence(opportunity: TrackerOpportunity, as_of: str) -> list[Evidence]:
    history_text = " | ".join(str(item["title"]) for item in _HISTORICAL_SESSIONS)
    history = Evidence.from_snapshot(
        kind="exact-prior-edition",
        source_url="https://web.archive.org/web/20260307124833/https://azureday.pl/",
        snapshot_text=history_text,
        excerpt=str(_HISTORICAL_SESSIONS[0]["title"]),
        retrieved_at=f"{as_of}T00:00:00Z",
    )
    trend_text = " | ".join(f"{topic}: {description}" for topic, _, description in _CANDIDATES)
    trend = Evidence.from_snapshot(
        kind="trend-signal",
        source_url="https://fixture.local/azureday-current-signals",
        snapshot_text=trend_text,
        excerpt=trend_text,
        retrieved_at=f"{as_of}T00:00:00Z",
    )
    tracker_text = f"{opportunity.name}; topics: {', '.join(opportunity.topics)}"
    tracker = Evidence.from_snapshot(
        kind="tracker-record",
        source_url=opportunity.sourceUrl or "https://fixture.local/tracker-record",
        snapshot_text=tracker_text,
        excerpt=opportunity.name,
        retrieved_at=f"{as_of}T00:00:00Z",
    )
    return [history, trend, tracker]


def _fit(talk: TrackerTalk | None) -> int:
    if talk is None:
        return 3_000
    return min(
        10_000,
        4_000
        + (2_000 if talk.stage == "Ready" else 0)
        + (2_000 if talk.demoReady else 0)
        + (2_000 if talk.topics else 0),
    )


def build_fixture_report(
    request: ResearchRunRequest,
    opportunity: TrackerOpportunity,
    talks: list[TrackerTalk],
) -> dict[str, Any]:
    evidence = _build_evidence(opportunity, request.options.as_of)
    history_evidence, trend_evidence, tracker_evidence = evidence
    base_talk = talks[0] if talks else None
    scored = []
    metadata: dict[str, tuple[str, str, list[Any], TopicHistory]] = {}

    for index, (topic_id, title, description) in enumerate(_CANDIDATES):
        historical_count = 1 if index in {0, 1, 8} else 0
        history = TopicHistory(
            topic_id=topic_id,
            counts_by_year={2026: historical_count},
            total_sessions_by_year={2026: len(_HISTORICAL_SESSIONS)},
            current_relevance_bp=9_500 - index * 250,
        )
        classification = classify_topic(history)
        dimensions = RecommendationDimensions(
            conference_relevance_bp=9_000 if historical_count else 7_500,
            current_industry_relevance_bp=history.current_relevance_bp,
            originality_bp=max(5_000, gap_score_bp(history)),
            technical_depth_bp=8_500,
            audience_value_bp=8_500,
            user_expertise_fit_bp=_fit(base_talk),
        )
        rec_id = f"rec_{hashlib.sha256(topic_id.encode()).hexdigest()[:12]}"
        scored_item = score_recommendation(rec_id, topic_id, dimensions)
        historical_claim_evidence = (
            history_evidence.evidence_id if historical_count else tracker_evidence.evidence_id
        )
        claims = [
            claim(
                f"The topic connects to the conference through {classification.category} programme or tracker evidence.",
                "history",
                [historical_claim_evidence],
            ),
            claim(
                "The deterministic fixture marks this as a current engineering signal; live-source validation is still required.",
                "trend",
                [trend_evidence.evidence_id],
            ),
        ]
        metadata[rec_id] = (title, description, claims, history)
        scored.append(scored_item)

    ranked = rank_recommendations(scored)[: request.options.max_recommendations]
    recommendations: list[dict[str, Any]] = []
    all_claims = []
    for rank, item in enumerate(ranked, 1):
        title, description, claims, history = metadata[item.rec_id]
        all_claims.extend(claims)
        recommendations.append(
            {
                "rank": rank,
                "rec_id": item.rec_id,
                "topic_id": item.topic_id,
                "title": title,
                "description": description,
                "why_it_matters": "It turns a current AI engineering concern into a concrete architecture and operating practice.",
                "historical_conference_connection": classify_topic(history).explanation,
                "current_industry_developments": "Fixture-backed signal for the tracer bullet; replace with live, cross-checked evidence in the next phase.",
                "novelty": "Moves beyond introductory agent construction toward production engineering trade-offs.",
                "technical_depth": "Intermediate to advanced architecture, implementation, and failure analysis.",
                "practical_applications": [
                    "Enterprise agent workflows",
                    "Azure platform engineering",
                ],
                "supporting_research": [trend_evidence.source_url],
                "tools_and_frameworks": ["Azure", "OpenTelemetry", "Microsoft Agent Framework"],
                "potential_demo": "Inject a controlled failure into an agent workflow and inspect recovery and traces.",
                "recommended_format": "45-minute technical session with live demo",
                "base_talk_id": base_talk.id if base_talk else None,
                "score_bp": item.score_bp,
                "score_breakdown_bp": item.score_breakdown_bp,
                "dimensions": item.dimensions.model_dump(),
                "claims": [entry.model_dump() for entry in claims],
                "evidence_ids": sorted(
                    {evidence_id for entry in claims for evidence_id in entry.evidence_ids}
                ),
            }
        )

    validate_claims(all_claims, evidence)
    sessions = [
        {
            **session,
            "session_id": f"session_{index}",
            "abstract": None,
            "conference_year": session["year"],
            "source_url": history_evidence.source_url,
            "evidence_ids": [history_evidence.evidence_id],
        }
        for index, session in enumerate(_HISTORICAL_SESSIONS, 1)
    ]
    trends = [
        {
            "topic_id": item.topic_id,
            "current_relevance_bp": metadata[item.rec_id][3].current_relevance_bp,
            "classification": classify_topic(metadata[item.rec_id][3]).category,
            "evidence_ids": [trend_evidence.evidence_id],
        }
        for item in ranked
    ]
    gaps = [
        {
            "topic_id": item.topic_id,
            "gap_bp": gap_score_bp(metadata[item.rec_id][3]),
            "reasoning_code": "UNDERREPRESENTED"
            if metadata[item.rec_id][3].counts_by_year[2026] == 0
            else "GROWING",
            "evidence_ids": [history_evidence.evidence_id, trend_evidence.evidence_id],
        }
        for item in ranked
    ]
    report_core: dict[str, Any] = {
        "schema_version": "cre-report/1",
        "status": "succeeded" if len(recommendations) >= 10 else "insufficient_evidence",
        "as_of": request.options.as_of,
        "conference": {
            "opportunity_id": opportunity.id,
            "name": opportunity.name,
            "official_url": opportunity.sourceUrl,
        },
        "conference_identity": {
            "audience": opportunity.audience,
            "historical_interests": [
                "Azure architecture",
                "AI applications",
                "identity automation",
            ],
            "presentation_preferences": ["Real-life use cases", "Technical demonstrations"],
            "evidence_ids": [history_evidence.evidence_id, tracker_evidence.evidence_id],
        },
        "history": {"editions": [{"year": 2026, "session_count": 3}], "sessions": sessions},
        "trends": trends,
        "gaps": gaps,
        "recommendations": recommendations,
        "suggested_original_talks": recommendations[:5],
        "limitations": [
            "The executable tracer bullet uses recorded fixture signals rather than live current-industry retrieval.",
            "Only one verified prior edition is represented; multi-year evolution requires more programme archives.",
            "Session speaker and organization fields were not present in the fixture and are explicitly marked.",
        ],
        "evidence": [item.model_dump(exclude={"snapshot_text"}) for item in evidence],
        "versions": {"schema": "1", "taxonomy": "fixture-v1", "scoring": "weights-v1"},
    }
    canonical = json.dumps(report_core, sort_keys=True, separators=(",", ":")).encode()
    report_core["report_sha256"] = hashlib.sha256(canonical).hexdigest()
    return report_core


def tracker_projection(report: dict[str, Any]) -> dict[str, Any]:
    sessions = report["history"]["sessions"]
    recommendations = report["recommendations"]
    evidence = report["evidence"]
    return {
        "opportunityId": report["conference"]["opportunity_id"],
        "conferenceName": report["conference"]["name"],
        "reviewedOn": report["as_of"],
        "editionEvidence": {
            "kind": "exact-prior-edition",
            "label": "Verified prior-edition fixture: 2026 programme",
            "url": sessions[0]["source_url"],
        },
        "recurringPatterns": report["conference_identity"]["historical_interests"],
        "representativeSessions": [
            {
                "title": item["title"],
                "theme": ", ".join(item["topics"]),
                "url": item["source_url"],
                "evidenceKind": "exact-prior-edition",
            }
            for item in sessions
        ],
        "recommendations": [
            {
                "title": item["title"],
                "rationale": item["why_it_matters"],
                "baseTalkId": item["base_talk_id"],
            }
            for item in recommendations
        ],
        "sources": sorted(
            [{"title": f"{item['kind']} source", "url": item["source_url"]} for item in evidence],
            key=lambda item: item["url"],
        ),
        "limitations": report["limitations"],
    }
