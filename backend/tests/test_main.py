import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from datetime import datetime, timedelta, timezone

from app.core.config import MQTTSettings, load_auth_settings
from app.main import create_app
from app.models.auth import AuthSession
import app.api.routes.auth as auth_routes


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


def test_backend_session_authentication_expiry_csrf_and_logout(
    monkeypatch: pytest.MonkeyPatch,
    database_engine: Engine,
) -> None:
    monkeypatch.setenv("ROBOTICS_AUTH_ENABLED", "true")
    monkeypatch.setenv("ROBOTICS_AUTH_USERNAME", "operator")
    monkeypatch.setenv("ROBOTICS_AUTH_PASSWORD", "secure-pass-123")
    monkeypatch.setenv("ROBOTICS_SESSION_TTL_MINUTES", "480")
    monkeypatch.setenv("ROBOTICS_COOKIE_SECURE", "false")
    monkeypatch.setenv("ROBOTICS_COOKIE_SAMESITE", "lax")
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

    with TestClient(app) as protected_client:
        read_only = protected_client.get("/api/fleet/summary")
        missing = protected_client.post("/api/fleet/initialize")
        protected_mutations = [
            protected_client.post("/api/plc/conveyor/start"),
            protected_client.post("/api/plc/emergency-stop", json={"active": True}),
            protected_client.put(
                "/api/robots/1",
                json={
                    "robot_code": "AMR-01",
                    "robot_type": "AMR",
                },
            ),
            protected_client.post(
                "/api/troubleshooting/incidents/1/recover"
            ),
        ]
        invalid_login = protected_client.post(
            "/api/auth/login",
            json={"username": "operator", "password": "wrong-password"},
        )
        login = protected_client.post(
            "/api/auth/login",
            json={"username": "operator", "password": "secure-pass-123"},
        )
        csrf_missing = protected_client.post("/api/fleet/initialize")
        csrf_wrong = protected_client.post(
            "/api/fleet/initialize",
            headers={"X-CSRF-Token": "wrong-token"},
        )
        csrf_valid = protected_client.post(
            "/api/fleet/initialize",
            headers={
                "X-CSRF-Token": login.json()["csrf_token"],
            },
        )
        me = protected_client.get("/api/auth/me")

        logout = protected_client.post(
            "/api/auth/logout",
            headers={
                "X-CSRF-Token": login.json()["csrf_token"],
            },
        )
        after_logout = protected_client.post("/api/fleet/initialize")

    assert read_only.status_code == 200
    assert missing.status_code == 401
    assert all(response.status_code == 401 for response in protected_mutations)
    assert invalid_login.status_code == 401
    assert login.status_code == 200
    assert login.json()["authenticated"] is True
    assert login.json()["csrf_token"]
    assert csrf_missing.status_code == 403
    assert csrf_wrong.status_code == 403
    assert csrf_valid.status_code == 200
    assert me.status_code == 200
    assert me.json()["authenticated"] is True
    assert logout.status_code == 200
    assert logout.json()["authenticated"] is False
    assert after_logout.status_code == 401


def test_expired_session_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
    database_engine: Engine,
) -> None:
    monkeypatch.setenv("ROBOTICS_AUTH_ENABLED", "true")
    monkeypatch.setenv("ROBOTICS_AUTH_USERNAME", "operator")
    monkeypatch.setenv("ROBOTICS_AUTH_PASSWORD", "secure-pass-123")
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

    with TestClient(app) as protected_client:
        login = protected_client.post(
            "/api/auth/login",
            json={"username": "operator", "password": "secure-pass-123"},
        )
        session_id = protected_client.cookies["robotics_session"]
        with app.state.session_factory() as session:
            record = session.get(AuthSession, session_id)
            record.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            session.commit()
        expired = protected_client.post(
            "/api/fleet/initialize",
            headers={"X-CSRF-Token": login.json()["csrf_token"]},
        )
        me = protected_client.get("/api/auth/me")

    assert expired.status_code == 401
    assert me.status_code == 200
    assert me.json()["authenticated"] is False


def test_production_auth_settings_fail_when_insecure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ROBOTICS_ENVIRONMENT", "production")
    monkeypatch.setenv("ROBOTICS_AUTH_ENABLED", "false")
    with pytest.raises(ValueError, match="ROBOTICS_AUTH_ENABLED"):
        load_auth_settings()

    monkeypatch.setenv("ROBOTICS_AUTH_ENABLED", "true")
    monkeypatch.setenv("ROBOTICS_AUTH_USERNAME", "operator")
    monkeypatch.setenv("ROBOTICS_AUTH_PASSWORD", "this-is-a-very-secure-password")
    monkeypatch.setenv("ROBOTICS_COOKIE_SECURE", "false")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://fleet.example.com")
    with pytest.raises(ValueError, match="ROBOTICS_COOKIE_SECURE"):
        load_auth_settings()

    monkeypatch.setenv("ROBOTICS_COOKIE_SECURE", "true")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://fleet.example.com")
    with pytest.raises(ValueError, match="HTTPS origins"):
        load_auth_settings()


def test_login_rate_limit(
    monkeypatch: pytest.MonkeyPatch,
    database_engine: Engine,
) -> None:
    monkeypatch.setenv("ROBOTICS_AUTH_ENABLED", "true")
    monkeypatch.setenv("ROBOTICS_AUTH_USERNAME", "operator")
    monkeypatch.setenv("ROBOTICS_AUTH_PASSWORD", "secure-pass-123")
    auth_routes._login_failures.clear()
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

    with TestClient(app) as protected_client:
        responses = [
            protected_client.post(
                "/api/auth/login",
                json={"username": "operator", "password": "wrong-password"},
            )
            for _ in range(6)
        ]

    assert responses[0].status_code == 401
    assert responses[4].status_code == 401
    assert responses[5].status_code == 429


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
