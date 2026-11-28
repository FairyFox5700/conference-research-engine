from fastapi.testclient import TestClient

from cre.api.app import app

BACKUP = {
    "version": 5,
    "opportunities": [
        {
            "id": "azureday-poland-2027",
            "name": "AzureDay Poland 2027",
            "sourceUrl": "https://sessionize.com/azureday-poland-2027/",
            "eventDate": "2027-03-11",
            "deadlineDate": "2026-11-30",
            "topics": ["Agentic AI", "Azure", "AI Engineering"],
            "audience": ["Developers", "Architects"],
        }
    ],
    "talks": [
        {
            "id": "reliable-agentic-workflows",
            "title": "Building Reliable Agentic Workflows on Azure",
            "pitch": "A practical production workflow",
            "stage": "Ready",
            "topics": ["Agentic AI", "Azure", "Cloud"],
            "audience": ["Developers", "Architects"],
            "demoReady": True,
        }
    ],
    "dismissedIds": [],
}


def test_fixture_research_run_produces_evidence_backed_ranked_report_and_tracker_export() -> None:
    client = TestClient(app)
    snapshot = client.post(
        "/v1/tracker-snapshots", json={"source": "backup-json", "payload": BACKUP}
    ).json()
    run = client.post(
        "/v1/research-runs",
        json={
            "snapshot_id": snapshot["snapshot_id"],
            "opportunity_id": "azureday-poland-2027",
            "options": {
                "history_editions": 3,
                "max_recommendations": 10,
                "as_of": "2026-11-28",
                "provider_profile": "fixture",
            },
        },
    )
    assert run.status_code == 201
    assert run.json()["status"] == "succeeded"

    report_response = client.get(f"/v1/research-runs/{run.json()['run_id']}/report")
    assert report_response.status_code == 200
    report = report_response.json()
    assert report["schema_version"] == "cre-report/1"
    assert report["status"] == "succeeded"
    assert len(report["recommendations"]) == 10
    assert [item["score_bp"] for item in report["recommendations"]] == sorted(
        [item["score_bp"] for item in report["recommendations"]], reverse=True
    )
    known_evidence = {item["evidence_id"] for item in report["evidence"]}
    for recommendation in report["recommendations"]:
        assert recommendation["claims"]
        assert set(recommendation["evidence_ids"]) <= known_evidence
        for item in recommendation["claims"]:
            assert set(item["evidence_ids"]) <= known_evidence
    assert report["limitations"]

    tracker = client.get(f"/v1/research-runs/{run.json()['run_id']}/report?format=tracker-v1")
    assert tracker.status_code == 200
    projected = tracker.json()
    assert projected["opportunityId"] == "azureday-poland-2027"
    assert len(projected["representativeSessions"]) >= 3
    assert len(projected["recommendations"]) == 10
    assert all(item["baseTalkId"] for item in projected["recommendations"])
    assert all(source["url"].startswith("https://") for source in projected["sources"])


def test_research_run_validates_recommendation_bounds() -> None:
    client = TestClient(app)
    response = client.post(
        "/v1/research-runs",
        json={
            "snapshot_id": "snap_missing",
            "opportunity_id": "missing",
            "options": {
                "history_editions": 3,
                "max_recommendations": 9,
                "as_of": "2026-11-28",
                "provider_profile": "fixture",
            },
        },
    )
    assert response.status_code == 422


def test_fixture_profile_rejects_unrecorded_conference_instead_of_fabricating() -> None:
    client = TestClient(app)
    backup = {
        **BACKUP,
        "opportunities": [
            {
                "id": "unknown-conference",
                "name": "Unknown Conference",
                "sourceUrl": "https://example.com/conference",
                "topics": ["AI"],
                "audience": ["Developers"],
            }
        ],
    }
    snapshot = client.post(
        "/v1/tracker-snapshots", json={"source": "backup-json", "payload": backup}
    ).json()
    response = client.post(
        "/v1/research-runs",
        json={
            "snapshot_id": snapshot["snapshot_id"],
            "opportunity_id": "unknown-conference",
            "options": {
                "history_editions": 3,
                "max_recommendations": 10,
                "as_of": "2026-11-28",
                "provider_profile": "fixture",
            },
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "fixture_not_available_for_conference"
