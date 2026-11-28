from fastapi.testclient import TestClient

from cre.api.app import app


def test_root_describes_service_and_links_api_documentation() -> None:
    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert response.json() == {
        "service": "Conference-Specific AI Research Engine",
        "version": "0.2.0",
        "status": "live-public",
        "docs": "/docs",
        "health": "/healthz",
    }


def test_speaker_tracker_origin_is_allowed_by_cors() -> None:
    response = TestClient(app).options(
        "/healthz",
        headers={
            "Origin": "https://fairyfox5700.github.io",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://fairyfox5700.github.io"
