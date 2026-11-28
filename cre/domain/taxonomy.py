from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class TopicDefinition:
    topic_id: str
    label: str
    patterns: tuple[str, ...]
    title_template: str
    demo: str
    tools: tuple[str, ...]


TOPICS = (
    TopicDefinition(
        "agent-reliability",
        "Agent reliability",
        (r"durab", r"retry", r"reliable", r"workflow", r"resilien"),
        "Beyond the Agent Demo: Reliable Workflows for {conference}",
        "Inject a tool failure and demonstrate retry, recovery, and trace inspection.",
        ("OpenTelemetry", "Durable execution", "Workflow orchestration"),
    ),
    TopicDefinition(
        "agent-evals-observability",
        "Agent evaluation and observability",
        (r"eval", r"opentelemetry", r"observab", r"trac", r"red team"),
        "The Production Agent Scorecard for {conference}",
        "Run a compact regression evaluation and inspect a failing trace.",
        ("OpenTelemetry", "Evaluation harnesses", "Tracing"),
    ),
    TopicDefinition(
        "mcp-security",
        "MCP and tool security",
        (
            r"\bmcp\b",
            r"model context protocol",
            r"prompt injection",
            r"tool security",
            r"guardrail",
        ),
        "MCP Threat Modeling: From Tool Call to Trust Boundary",
        "Exploit and then contain an unsafe tool call.",
        ("MCP", "Policy enforcement", "Threat modeling"),
    ),
    TopicDefinition(
        "rag-search",
        "RAG and search",
        (
            r"\brag\b",
            r"retrieval",
            r"vector search",
            r"embedding",
            r"grounding",
            r"semantic search",
        ),
        "RAG That Can Defend Its Answer",
        "Compare an ungrounded answer with a cited retrieval pipeline.",
        ("Vector search", "Embeddings", "Retrieval evaluation"),
    ),
    TopicDefinition(
        "small-model-routing",
        "Small models and routing",
        (r"small language model", r"small model", r"model routing", r"inference", r"quantiz"),
        "Use the Smallest Model That Works",
        "Route three tasks across models and compare quality, latency, and cost.",
        ("Model routers", "Small language models", "Benchmarks"),
    ),
    TopicDefinition(
        "ai-assisted-dev",
        "AI-assisted development",
        (r"copilot", r"ai assisted", r"ai-assisted", r"vibe cod", r"coding agent", r"claude code"),
        "From AI-Generated Code to Governed Delivery",
        "Generate a change, test it, and stop an unsafe patch at a review gate.",
        ("GitHub Copilot", "CI", "Policy gates"),
    ),
    TopicDefinition(
        "platform-engineering",
        "Platform engineering",
        (
            r"platform engineering",
            r"kubernetes",
            r"container",
            r"internal developer",
            r"self-service",
            r"\baks\b",
        ),
        "The Agent-Ready Internal Developer Platform",
        "Provision an isolated workspace with policy and telemetry.",
        ("Kubernetes", "Platform engineering", "GitOps"),
    ),
    TopicDefinition(
        "identity-security",
        "Identity and zero trust",
        (r"identity", r"zero trust", r"entra", r"least privilege", r"\biam\b", r"security"),
        "Who Is the Agent? Identity and Least-Privilege Actions",
        "Issue scoped credentials and reject an over-privileged action.",
        ("Workload identity", "Zero trust", "Audit logs"),
    ),
    TopicDefinition(
        "data-agents",
        "Data agents and analytics",
        (r"fabric", r"data agent", r"analytics", r"lakehouse", r"semantic layer", r"data platform"),
        "From Data Context to Reliable Action",
        "Ground a data agent in a governed semantic model and require approval for a write.",
        ("Microsoft Fabric", "Semantic models", "Data agents"),
    ),
    TopicDefinition(
        "human-authority",
        "Human authority in agent systems",
        (
            r"human approval",
            r"human-in-the-loop",
            r"human in the loop",
            r"approval",
            r"escalat",
            r"multi-agent",
        ),
        "Human Approval Is an API",
        "Pause, approve, reject, escalate, and resume one workflow.",
        ("Durable state", "Approval APIs", "Audit trails"),
    ),
    TopicDefinition(
        "ai-agents",
        "AI agents",
        (r"\bagent", r"multi-agent", r"autogen", r"semantic kernel", r"agent framework"),
        "Engineering AI Agents Beyond the Happy Path",
        "Build one tool-using agent and expose its failure modes.",
        ("Agent frameworks", "Tool calling", "Structured outputs"),
    ),
    TopicDefinition(
        "ai-security-governance",
        "AI security and governance",
        (r"responsible ai", r"governance", r"compliance", r"policy", r"threat model"),
        "Governance That Runs in the Agent Loop",
        "Enforce a policy decision before a consequential tool call.",
        ("Policy engines", "Responsible AI", "Auditability"),
    ),
    TopicDefinition(
        "cloud-architecture",
        "Cloud architecture",
        (r"azure", r"cloud", r"architecture", r"serverless", r"distributed"),
        "Cloud Architecture for Production AI Systems",
        "Trace a request across model, retrieval, tool, and data boundaries.",
        ("Cloud architecture", "Serverless", "Distributed systems"),
    ),
    TopicDefinition(
        "devops-cicd",
        "DevOps and delivery",
        (r"devops", r"ci/cd", r"pipeline", r"github actions", r"release"),
        "Continuous Delivery for AI Behavior",
        "Promote an agent only after deterministic and behavioral checks pass.",
        ("GitHub Actions", "Release gates", "Evaluation suites"),
    ),
    TopicDefinition(
        "dotnet-ai",
        ".NET AI engineering",
        (r"\.net", r"c#", r"aspire", r"blazor", r"maui"),
        "Production AI Engineering with .NET",
        "Run a typed .NET agent workflow with traces and approval.",
        (".NET", "Microsoft Agent Framework", "Aspire"),
    ),
    TopicDefinition(
        "power-platform",
        "Power Platform and Copilot Studio",
        (r"power platform", r"power apps", r"power automate", r"copilot studio", r"dataverse"),
        "From Copilot Studio Demo to Governed Service",
        "Evaluate, trace, and approve a business-agent action.",
        ("Copilot Studio", "Power Platform", "Dataverse"),
    ),
)


def normalise(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).casefold()


def match_topics(text: str, limit: int = 6) -> list[TopicDefinition]:
    value = normalise(text)
    scored: list[tuple[int, str, TopicDefinition]] = []
    for topic in TOPICS:
        score = sum(1 for pattern in topic.patterns if re.search(pattern, value, re.I))
        if score:
            scored.append((score, topic.topic_id, topic))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [item[2] for item in scored[:limit]]


def topic_by_id(topic_id: str) -> TopicDefinition:
    return next(topic for topic in TOPICS if topic.topic_id == topic_id)
