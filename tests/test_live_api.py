from fastapi.testclient import TestClient

import cre.api.app as app_module


def test_stateless_live_research_endpoint_returns_report(monkeypatch) -> None:
    expected = {
        "schema_version": "cre-report/1",
        "status": "insufficient_evidence",
        "conference": {"opportunity_id": "any", "name": "Any", "official_url": None},
        "history": {"editions": [], "sessions": []},
        "trends": [],
        "gaps": [],
        "recommendations": [],
        "suggested_original_talks": [],
        "limitations": ["No evidence"],
        "evidence": [],
    }
    monkeypatch.setattr(app_module, "build_live_report", lambda request, fetcher=None: expected)
    client = TestClient(app_module.app)
    response = client.post(
        "/v1/live-research",
        json={
            "source": "tracker-ui",
            "opportunity": {"id": "any", "name": "Any"},
            "talks": [],
            "options": {"as_of": "2026-11-28", "max_recommendations": 10},
        },
        headers={"Origin": "https://fairyfox5700.github.io"},
    )
    assert response.status_code == 200
    assert response.json() == expected
    assert response.headers["cache-control"].startswith("public, s-maxage=3600")
    assert response.headers["access-control-allow-origin"] == "https://fairyfox5700.github.io"
