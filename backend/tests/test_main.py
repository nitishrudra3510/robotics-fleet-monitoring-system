import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

from app.core.config import MQTTSettings
from app.main import create_app


def test_root(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "name": "Robotics Fleet Monitoring & Support API",
        "status": "running",
    }


def test_health(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_localhost_cors_origin_is_allowed(client: TestClient) -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert (
        response.headers["access-control-allow-origin"]
        == "http://localhost:5173"
    )


def test_loopback_cors_origin_is_allowed(client: TestClient) -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert (
        response.headers["access-control-allow-origin"]
        == "http://127.0.0.1:5173"
    )


def test_arbitrary_cors_origin_is_not_allowed(client: TestClient) -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_configured_cors_origin_is_allowed_and_other_origins_are_rejected(
    monkeypatch: pytest.MonkeyPatch,
    database_engine: Engine,
) -> None:
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://fleet.example.com")
    app = create_app(
        database_engine=database_engine,
        simulation_interval_seconds=3600,
        mqtt_settings=MQTTSettings(
            enabled=False,
            broker_host="127.0.0.1",
            broker_port=1883,
            username=None,
            password=None,
            client_id="robotics-fleet-test",
        ),
    )

    with TestClient(app) as configured_client:
        allowed = configured_client.options(
            "/health",
            headers={
                "Origin": "https://fleet.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        rejected = configured_client.options(
            "/health",
            headers={
                "Origin": "https://untrusted.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert allowed.status_code == 200
    assert (
        allowed.headers["access-control-allow-origin"]
        == "https://fleet.example.com"
    )
    assert rejected.status_code == 400
    assert "access-control-allow-origin" not in rejected.headers
