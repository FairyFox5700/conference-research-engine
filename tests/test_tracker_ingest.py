from fastapi.testclient import TestClient

from cre.api.app import app

VALID_BACKUP = {
    "version": 5,
    "opportunities": [
        {
            "id": "azureday-poland-2027",
            "name": "AzureDay Poland 2027",
            "sourceUrl": "https://sessionize.com/azureday-poland-2027/",
            "eventDate": "2027-03-11",
            "deadlineDate": "2026-11-30",
            "topics": ["Agentic AI", "Azure"],
            "audience": ["Developers", "Architects"],
        },
        {
            "id": "dismissed",
            "name": "Dismissed Conference",
            "sourceUrl": "https://example.com/dismissed",
        },
    ],
    "talks": [
        {
            "id": "reliable-agentic-workflows",
            "title": "Building Reliable Agentic Workflows on Azure",
            "pitch": "Production workflow engineering",
            "stage": "Ready",
            "topics": ["Agentic AI", "Azure"],
            "audience": ["Developers", "Architects"],
            "demoReady": True,
        }
    ],
    "dismissedIds": ["dismissed"],
}


def test_ingest_valid_v5_is_idempotent_and_excludes_dismissed_conferences() -> None:
    client = TestClient(app)

    first = client.post(
        "/v1/tracker-snapshots", json={"source": "backup-json", "payload": VALID_BACKUP}
    )
    assert first.status_code == 201
    body = first.json()
    assert body["snapshot_id"].startswith("snap_")
    assert body["counts"] == {"opportunities": 1, "talks": 1}

    second = client.post(
        "/v1/tracker-snapshots", json={"source": "backup-json", "payload": VALID_BACKUP}
    )
    assert second.status_code == 200
    assert second.json()["snapshot_id"] == body["snapshot_id"]

    conferences = client.get(f"/v1/tracker-snapshots/{body['snapshot_id']}/conferences")
    assert conferences.status_code == 200
    assert conferences.json() == [
        {
            "opportunity_id": "azureday-poland-2027",
            "name": "AzureDay Poland 2027",
            "eventDate": "2027-03-11",
            "deadlineDate": "2026-11-30",
            "sourceUrl": "https://sessionize.com/azureday-poland-2027/",
        }
    ]


def test_ingest_rejects_non_v5_tracker_state() -> None:
    client = TestClient(app)
    invalid = {**VALID_BACKUP, "version": 4}
    response = client.post(
        "/v1/tracker-snapshots", json={"source": "backup-json", "payload": invalid}
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == "version"
