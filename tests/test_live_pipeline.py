from __future__ import annotations

from urllib.parse import urlparse

from cre.domain.models import LiveResearchRequest
from cre.live_pipeline import FetchResult, build_live_report


class FakeFetcher:
    def __init__(self, responses: dict[str, FetchResult]) -> None:
        self.responses = responses
        self.requested: list[str] = []

    def fetch(self, url: str) -> FetchResult:
        self.requested.append(url)
        return self.responses.get(
            url, FetchResult(url=url, status=404, content_type="text/plain", text="")
        )


SIGNAL_TITLES = [
    "Reliable AI agent workflows with durable retries",
    "Evaluating and tracing agent systems with OpenTelemetry",
    "MCP tool security and prompt injection defenses",
    "Retrieval augmented generation with vector search",
    "Small language model inference and model routing",
    "GitHub Copilot and AI assisted development",
    "Platform engineering with Kubernetes and containers",
    "Identity governance and zero trust for AI",
    "Microsoft Fabric data agents and analytics",
    "Human approval patterns for multi-agent systems",
]


def request_for(opportunity_id: str = "all-conference") -> LiveResearchRequest:
    return LiveResearchRequest.model_validate(
        {
            "source": "tracker-ui",
            "opportunity": {
                "id": opportunity_id,
                "name": "All Conference 2027",
                "sourceUrl": "https://sessionize.com/all-conference-2027/",
                "eventDate": "2027-05-01",
                "topics": ["Agentic AI", "Azure", "Cloud", "Data"],
                "audience": ["Developers", "Architects"],
            },
            "talks": [
                {
                    "id": "reliable-agentic-workflows",
                    "title": "Building Reliable Agentic Workflows on Azure",
                    "stage": "Ready",
                    "topics": ["Agentic AI", "Azure"],
                    "audience": ["Developers", "Architects"],
                    "demoReady": True,
                }
            ],
            "options": {
                "as_of": "2026-11-28",
                "history_editions": 3,
                "max_recommendations": 10,
            },
        }
    )


def test_live_pipeline_builds_ten_provenance_checked_recommendations() -> None:
    cfp_url = "https://sessionize.com/all-conference-2027/"
    cfp = """
      <html><head><title>All Conference 2027</title></head><body>
      <p>For AI engineers, developers and architects working on agents, Azure, cloud and data.</p>
      <iframe src="https://sessionize.com/api/v2/abcd1234/view/Sessions"></iframe>
      </body></html>
    """
    sessions_url = "https://sessionize.com/api/v2/abcd1234/view/Sessions?under=True"
    sessions = """
      <article data-sessionid="1"><h3>Reliable agent workflows in production</h3><time>2026-05-01</time></article>
      <article data-sessionid="2"><h3>Identity and zero trust for cloud applications</h3><time>2026-05-01</time></article>
      <article data-sessionid="3"><h3>RAG with enterprise data</h3><time>2026-05-01</time></article>
    """
    hn_url_prefix = "https://hn.algolia.com/api/v1/search_by_date"
    arxiv_url_prefix = "https://export.arxiv.org/api/query"
    hn_url = next(
        url for url in _expected_signal_urls(request_for()) if url.startswith(hn_url_prefix)
    )
    arxiv_url = next(
        url for url in _expected_signal_urls(request_for()) if url.startswith(arxiv_url_prefix)
    )
    fetcher = FakeFetcher(
        {
            cfp_url: FetchResult(cfp_url, 200, "text/html", cfp),
            sessions_url: FetchResult(sessions_url, 200, "text/html", sessions),
            hn_url: FetchResult(
                hn_url,
                200,
                "application/json",
                '{"hits":['
                + ",".join(
                    f'{{"title":"{title}","url":"https://example.com/{i}","created_at":"2026-11-{i + 1:02d}T00:00:00Z"}}'
                    for i, title in enumerate(SIGNAL_TITLES)
                )
                + "]}",
            ),
            arxiv_url: FetchResult(arxiv_url, 200, "application/atom+xml", "<feed></feed>"),
        }
    )

    report = build_live_report(request_for(), fetcher)

    assert report["schema_version"] == "cre-report/1"
    assert report["conference"]["opportunity_id"] == "all-conference"
    assert report["coverage"]["grade"] == "partial"
    assert len(report["recommendations"]) == 10
    assert len(report["history"]["sessions"]) == 3
    known = {item["evidence_id"] for item in report["evidence"]}
    for recommendation in report["recommendations"]:
        assert recommendation["editorial"] is True
        assert set(recommendation["evidence_ids"]) <= known
        assert recommendation["claims"]
    assert all(urlparse(url).hostname != "fixture.local" for url in fetcher.requested)


def _expected_signal_urls(request: LiveResearchRequest) -> list[str]:
    from cre.live_pipeline import signal_urls

    return signal_urls(request)


def test_blocked_social_source_returns_honest_insufficient_report_without_fetching_it() -> None:
    request = request_for("linkedin-only")
    request.opportunity.sourceUrl = "https://www.linkedin.com/posts/example"
    fetcher = FakeFetcher({})

    report = build_live_report(request, fetcher)

    assert report["status"] == "insufficient_evidence"
    assert report["coverage"]["grade"] == "none"
    assert "https://www.linkedin.com/posts/example" not in fetcher.requested
    assert any("blocked" in item.lower() for item in report["limitations"])
