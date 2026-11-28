from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import socket
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any, Protocol
from urllib.parse import urlencode, urlparse

import httpx

from cre.domain.analysis import RecommendationDimensions, score_recommendation
from cre.domain.models import LiveResearchRequest, TrackerTalk
from cre.domain.taxonomy import TopicDefinition, match_topics, topic_by_id
from cre.provenance.evidence import Evidence, claim, validate_claims

_USER_AGENT = "ConferenceResearchEngine/0.2 (+https://conference-research-engine.vercel.app)"
_BLOCKED_HOSTS = {
    "linkedin.com",
    "www.linkedin.com",
    "meetup.com",
    "www.meetup.com",
    "facebook.com",
    "www.facebook.com",
    "x.com",
    "www.x.com",
    "twitter.com",
    "www.twitter.com",
    "eventbrite.com",
    "www.eventbrite.com",
}
_SESSIONIZE_ID = re.compile(r"sessionize\.com/api/v2/([a-z0-9]+)/view/", re.I)


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int
    content_type: str
    text: str
    error: str | None = None


class Fetcher(Protocol):
    def fetch(self, url: str) -> FetchResult: ...


class _TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        value = re.sub(r"\s+", " ", data).strip()
        if value:
            self.parts.append(value)


class HttpFetcher:
    def __init__(self, timeout_s: float = 10.0, max_bytes: int = 2_000_000) -> None:
        self.timeout_s = timeout_s
        self.max_bytes = max_bytes

    def fetch(self, url: str) -> FetchResult:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or not host or host in _BLOCKED_HOSTS:
            return FetchResult(url, 0, "", "", "blocked_host")
        if _is_private_host(host):
            return FetchResult(url, 0, "", "", "dns_private")
        try:
            with httpx.Client(
                timeout=self.timeout_s,
                follow_redirects=False,
                headers={
                    "User-Agent": _USER_AGENT,
                    "Accept": "text/html,application/json,application/xml,text/xml",
                },
            ) as client:
                response = client.get(url)
            content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
            if response.status_code >= 300 and response.status_code < 400:
                return FetchResult(
                    url, response.status_code, content_type, "", "redirect_not_followed"
                )
            body = response.content[: self.max_bytes]
            return FetchResult(
                url, response.status_code, content_type, body.decode("utf-8", "ignore")
            )
        except (httpx.HTTPError, OSError) as exc:
            return FetchResult(url, 0, "", "", type(exc).__name__)


def _is_private_host(host: str) -> bool:
    try:
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return False
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return True
    return False


def _html_text(raw: str) -> str:
    parser = _TextParser()
    parser.feed(raw)
    return " ".join(parser.parts)


def _query(request: LiveResearchRequest) -> str:
    values = [value for value in request.opportunity.topics[:4] if value]
    if not values:
        values = [request.opportunity.name]
    return " ".join(values)[:180]


def signal_urls(request: LiveResearchRequest) -> list[str]:
    query = _query(request)
    hn = "https://hn.algolia.com/api/v1/search_by_date?" + urlencode(
        {"query": query, "tags": "story", "hitsPerPage": 50}
    )
    arxiv_terms = "+AND+".join(f"all:{part}" for part in re.findall(r"[A-Za-z0-9.#+-]+", query)[:5])
    arxiv = (
        "https://export.arxiv.org/api/query?"
        f"search_query={arxiv_terms or 'all:AI'}&start=0&max_results=30&sortBy=submittedDate&sortOrder=descending"
    )
    return [
        hn,
        arxiv,
        "https://devblogs.microsoft.com/foundry/feed/",
        "https://www.cncf.io/feed/",
        "https://aws.amazon.com/about-aws/whats-new/recent/feed/",
    ]


def _parse_hn(result: FetchResult) -> list[tuple[str, str]]:
    if result.status != 200:
        return []
    try:
        payload = json.loads(result.text)
    except json.JSONDecodeError:
        return []
    items: list[tuple[str, str]] = []
    for hit in payload.get("hits", [])[:50]:
        title = str(hit.get("title") or "").strip()
        url = str(hit.get("url") or "").strip()
        if title and url.startswith("https://"):
            items.append((title, url))
    return items


def _parse_arxiv(result: FetchResult) -> list[tuple[str, str]]:
    if result.status != 200:
        return []
    try:
        root = ET.fromstring(result.text)
    except ET.ParseError:
        return []
    namespace = {"a": "http://www.w3.org/2005/Atom"}
    items: list[tuple[str, str]] = []
    for entry in root.findall("a:entry", namespace)[:30]:
        title = re.sub(r"\s+", " ", entry.findtext("a:title", "", namespace)).strip()
        url = entry.findtext("a:id", "", namespace).strip()
        if title and url.startswith("http"):
            items.append((title, url.replace("http://", "https://", 1)))
    return items


def _parse_rss(result: FetchResult) -> list[tuple[str, str]]:
    if result.status != 200:
        return []
    try:
        root = ET.fromstring(result.text)
    except ET.ParseError:
        return []
    items: list[tuple[str, str]] = []
    for item in root.findall(".//item")[:40]:
        title = re.sub(r"\s+", " ", item.findtext("title", "")).strip()
        url = item.findtext("link", "").strip()
        if title and url.startswith("https://"):
            items.append((title, url))
    return items


def _session_blocks(raw: str) -> list[tuple[str, int, str]]:
    sessions: list[tuple[str, int, str]] = []
    blocks = re.findall(
        r"<(?P<tag>article|div)[^>]*data-sessionid=[\"'](?P<id>[^\"']+)[\"'][^>]*>(?P<body>.*?)</(?P=tag)>",
        raw,
        re.I | re.S,
    )
    for _tag, session_id, body in blocks:
        heading = re.search(r"<h[1-6][^>]*>(.*?)</h[1-6]>", body, re.I | re.S)
        if not heading:
            continue
        title = _html_text(heading.group(1)).strip()
        year_match = re.search(r"\b(20\d{2})-\d{2}-\d{2}", body)
        if len(title) < 8 or re.fullmatch(r"(?i)\s*(tbd|tbc|break|lunch|registration)\s*", title):
            continue
        year = int(year_match.group(1)) if year_match else 0
        sessions.append((title, year, session_id))
    return sessions


def _target_year(request: LiveResearchRequest) -> int:
    for value in (request.opportunity.eventDate or "", request.opportunity.name):
        match = re.search(r"\b(20\d{2})\b", value)
        if match:
            return int(match.group(1))
    return int(request.options.as_of[:4]) + 1


def _fit(talks: list[TrackerTalk], topic: TopicDefinition) -> tuple[int, str | None]:
    best_score = 3_000
    best_id: str | None = None
    for talk in talks:
        text = " ".join([talk.title, talk.pitch, *talk.topics])
        overlap = any(item.topic_id == topic.topic_id for item in match_topics(text, limit=8))
        score = (
            3_000
            + (3_000 if overlap else 0)
            + (2_000 if talk.stage == "Ready" else 0)
            + (2_000 if talk.demoReady else 0)
        )
        if score > best_score:
            best_score, best_id = min(score, 10_000), talk.id
    return best_score, best_id


def _evidence_dict(evidence: list[Evidence]) -> list[dict[str, Any]]:
    unique: dict[str, Evidence] = {item.evidence_id: item for item in evidence}
    return [item.model_dump(exclude={"snapshot_text"}) for item in unique.values()]


def build_live_report(
    request: LiveResearchRequest,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    source = fetcher or HttpFetcher()
    as_of = request.options.as_of
    retrieved_at = f"{as_of}T00:00:00Z"
    opportunity = request.opportunity
    limitations: list[str] = []
    evidence: list[Evidence] = []
    all_claims = []
    tracker_snapshot = f"{opportunity.name}; topics: {', '.join(opportunity.topics)}; audience: {', '.join(opportunity.audience)}"
    tracker_evidence = Evidence.from_snapshot(
        kind="tracker-record",
        source_url=opportunity.sourceUrl or "https://conference-research-engine.vercel.app/",
        snapshot_text=tracker_snapshot,
        excerpt=opportunity.name,
        retrieved_at=retrieved_at,
    )
    evidence.append(tracker_evidence)

    official_text = ""
    source_url = opportunity.sourceUrl or ""
    official_result: FetchResult | None = None
    source_host = (urlparse(source_url).hostname or "").lower()
    if source_url.startswith("https://") and source_host not in _BLOCKED_HOSTS:
        official_result = source.fetch(source_url)
        if official_result.status == 200 and official_result.text:
            official_text = _html_text(official_result.text)
            excerpt = opportunity.name if opportunity.name in official_text else official_text[:160]
            if excerpt:
                evidence.append(
                    Evidence.from_snapshot(
                        kind="current-program-evidence",
                        source_url=source_url,
                        snapshot_text=official_text,
                        excerpt=excerpt,
                        retrieved_at=retrieved_at,
                    )
                )
        else:
            limitations.append(
                "The official conference page could not be retrieved; tracker fields were used as conference evidence."
            )
    elif source_url:
        limitations.append(
            "The conference source host is blocked from automated retrieval; it was not fetched."
        )
    else:
        limitations.append("The tracker record has no official conference URL.")

    sessions: list[dict[str, Any]] = []
    target_year = _target_year(request)
    if official_result and official_result.status == 200:
        for api_id in sorted(set(_SESSIONIZE_ID.findall(official_result.text)))[:3]:
            session_url = f"https://sessionize.com/api/v2/{api_id}/view/Sessions?under=True"
            session_result = source.fetch(session_url)
            if session_result.status != 200:
                continue
            for title, year, session_id in _session_blocks(session_result.text):
                if year and year >= target_year:
                    continue
                session_topics = [topic.topic_id for topic in match_topics(title, limit=3)]
                session_evidence = Evidence.from_snapshot(
                    kind="exact-prior-edition" if year else "related-organizer-evidence",
                    source_url=f"{session_url}#session-{session_id}",
                    snapshot_text=title,
                    excerpt=title,
                    retrieved_at=retrieved_at,
                )
                evidence.append(session_evidence)
                sessions.append(
                    {
                        "session_id": session_id,
                        "title": title,
                        "abstract": None,
                        "conference_year": year or None,
                        "track": None,
                        "speaker": None,
                        "organization": None,
                        "format": "Session",
                        "technical_level": None,
                        "technologies": [],
                        "topics": session_topics,
                        "source_url": session_url,
                        "evidence_ids": [session_evidence.evidence_id],
                    }
                )

    urls = signal_urls(request)
    with ThreadPoolExecutor(max_workers=len(urls)) as executor:
        signal_results = list(executor.map(source.fetch, urls))
    signal_items: list[tuple[str, str]] = []
    if signal_results:
        signal_items.extend(_parse_hn(signal_results[0]))
    if len(signal_results) > 1:
        signal_items.extend(_parse_arxiv(signal_results[1]))
    for feed_result in signal_results[2:]:
        signal_items.extend(_parse_rss(feed_result))
    topic_signals: dict[str, list[tuple[str, Evidence]]] = {}
    for index, (title, url) in enumerate(signal_items):
        matched = match_topics(title, limit=4)
        if not matched:
            continue
        item_evidence = Evidence.from_snapshot(
            kind="trend-signal",
            source_url=f"{url}#cre-signal-{index}",
            snapshot_text=title,
            excerpt=title,
            retrieved_at=retrieved_at,
        )
        evidence.append(item_evidence)
        for topic in matched:
            topic_signals.setdefault(topic.topic_id, []).append((title, item_evidence))
    if not topic_signals:
        limitations.append(
            "No recent public HN or arXiv signals matched the engine taxonomy; no trend claim was inferred."
        )

    conference_text = " ".join([opportunity.name, *opportunity.topics, official_text])
    conference_topics = {topic.topic_id for topic in match_topics(conference_text, limit=12)}
    history_counts: dict[str, int] = {}
    history_evidence_by_topic: dict[str, str] = {}
    for session in sessions:
        for topic_id in session["topics"]:
            history_counts[topic_id] = history_counts.get(topic_id, 0) + 1
            history_evidence_by_topic.setdefault(topic_id, session["evidence_ids"][0])

    candidates = sorted(
        topic_signals,
        key=lambda topic_id: (
            0 if topic_id in conference_topics else 1,
            -len(topic_signals[topic_id]),
            topic_id,
        ),
    )
    recommendations: list[dict[str, Any]] = []
    for topic_id in candidates[: request.options.max_recommendations]:
        topic = topic_by_id(topic_id)
        signals = topic_signals[topic_id]
        current_bp = min(10_000, 4_000 + len(signals) * 1_000)
        conference_bp = 9_000 if topic_id in conference_topics else 5_000
        originality_bp = 9_000 if history_counts.get(topic_id, 0) == 0 else 5_000
        fit_bp, base_talk_id = _fit(request.talks, topic)
        dimensions = RecommendationDimensions(
            conference_relevance_bp=conference_bp,
            current_industry_relevance_bp=current_bp,
            originality_bp=originality_bp,
            technical_depth_bp=7_000,
            audience_value_bp=7_000 if opportunity.audience else 5_000,
            user_expertise_fit_bp=fit_bp,
        )
        rec_id = f"rec_{hashlib.sha256((opportunity.id + topic_id).encode()).hexdigest()[:12]}"
        scored = score_recommendation(rec_id, topic_id, dimensions)
        claims = [
            claim(
                f"{topic.label} is relevant to the conference record or its retrieved public description.",
                "fit",
                [tracker_evidence.evidence_id],
            ),
            claim(
                f"A recent public signal discusses {topic.label.lower()}: {signals[0][0]}",
                "trend",
                [signals[0][1].evidence_id],
            ),
        ]
        if topic_id in history_evidence_by_topic:
            claims.append(
                claim(
                    f"The retrieved programme contains {history_counts[topic_id]} session(s) classified under {topic.label.lower()}.",
                    "history",
                    [history_evidence_by_topic[topic_id]],
                )
            )
        all_claims.extend(claims)
        recommendations.append(
            {
                "rank": 0,
                "rec_id": rec_id,
                "topic_id": topic_id,
                "title": topic.title_template.format(conference=opportunity.name),
                "description": f"A conference-specific technical session on {topic.label.lower()}, grounded in the retrieved conference record and recent public signals.",
                "why_it_matters": "The topic combines conference fit with recent, directly cited engineering discussion.",
                "historical_conference_connection": "Verified programme coverage found."
                if topic_id in history_evidence_by_topic
                else "No verified historical session was found; this is presented as a gap opportunity.",
                "current_industry_developments": signals[0][0],
                "novelty": "Underrepresented in the retrieved programme."
                if topic_id not in history_evidence_by_topic
                else "A deeper production-oriented continuation of prior coverage.",
                "technical_depth": "Intermediate to advanced implementation and architecture.",
                "practical_applications": [topic.label, "Production engineering"],
                "supporting_research": [signals[0][1].source_url],
                "tools_and_frameworks": list(topic.tools),
                "potential_demo": topic.demo,
                "recommended_format": "45-minute technical session with live demo",
                "base_talk_id": base_talk_id,
                "score_bp": scored.score_bp,
                "score_breakdown_bp": scored.score_breakdown_bp,
                "dimensions": scored.dimensions.model_dump(),
                "claims": [item.model_dump() for item in claims],
                "evidence_ids": sorted(
                    {evidence_id for item in claims for evidence_id in item.evidence_ids}
                ),
                "editorial": True,
            }
        )
    recommendations.sort(key=lambda item: (-item["score_bp"], item["topic_id"], item["rec_id"]))
    for rank, item in enumerate(recommendations, 1):
        item["rank"] = rank

    validate_claims(all_claims, evidence)
    real_sessions = len(sessions)
    coverage_grade = "full" if real_sessions >= 8 else "partial" if real_sessions else "none"
    status = "succeeded" if len(recommendations) >= 10 else "insufficient_evidence"
    if real_sessions == 0:
        limitations.append(
            "No extractable prior-edition programme was verified; absence in this report is not proof that a topic was never covered."
        )
    if len(recommendations) < 10:
        limitations.append(
            f"Only {len(recommendations)} topics had both conference evidence and a recent public signal; recommendations were not padded."
        )
    limitations.append(
        "Talk titles and demo concepts are curated editorial templates; evidence supports topic priority, not the wording."
    )

    trends = [
        {
            "topic_id": item["topic_id"],
            "current_relevance_bp": item["dimensions"]["current_industry_relevance_bp"],
            "classification": "underrepresented"
            if history_counts.get(item["topic_id"], 0) == 0
            else "established",
            "evidence_ids": [item["claims"][1]["evidence_ids"][0]],
        }
        for item in recommendations
    ]
    gaps = [
        {
            "topic_id": item["topic_id"],
            "gap_bp": item["dimensions"]["originality_bp"],
            "reasoning_code": "UNDERREPRESENTED"
            if history_counts.get(item["topic_id"], 0) == 0
            else "ESTABLISHED",
            "evidence_ids": item["evidence_ids"],
        }
        for item in recommendations
    ]
    editions = sorted(
        [
            {
                "year": year,
                "session_count": sum(session["conference_year"] == year for session in sessions),
            }
            for year in {
                session["conference_year"] for session in sessions if session["conference_year"]
            }
        ],
        key=lambda item: item["year"],
    )
    historical_labels = [topic_by_id(topic_id).label for topic_id in sorted(history_counts)]
    if not historical_labels:
        historical_labels = [
            topic_by_id(topic_id).label for topic_id in sorted(conference_topics)[:6]
        ]
    report_core: dict[str, Any] = {
        "schema_version": "cre-report/1",
        "status": status,
        "as_of": as_of,
        "conference": {
            "opportunity_id": opportunity.id,
            "name": opportunity.name,
            "official_url": opportunity.sourceUrl,
        },
        "coverage": {
            "grade": coverage_grade,
            "verified_prior_sessions": real_sessions,
            "signal_sources": sum(result.status == 200 for result in signal_results),
        },
        "conference_identity": {
            "audience": opportunity.audience,
            "historical_interests": historical_labels,
            "presentation_preferences": ["Technical session", "Evidence-backed live demo"],
            "evidence_ids": [tracker_evidence.evidence_id],
        },
        "history": {"editions": editions, "sessions": sessions},
        "trends": trends,
        "gaps": gaps,
        "recommendations": recommendations,
        "suggested_original_talks": recommendations[:5],
        "limitations": limitations,
        "evidence": _evidence_dict(evidence),
        "versions": {"schema": "1", "taxonomy": "public-v1", "scoring": "weights-v1"},
    }
    canonical = json.dumps(report_core, sort_keys=True, separators=(",", ":")).encode()
    report_core["report_sha256"] = hashlib.sha256(canonical).hexdigest()
    return report_core
