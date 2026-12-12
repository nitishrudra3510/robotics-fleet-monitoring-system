import json
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

import paho.mqtt.client as mqtt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

from app.core.config import MQTTSettings, load_mqtt_settings
from app.main import create_app
from app.mqtt.service import MQTTService


def mqtt_settings(**overrides: Any) -> MQTTSettings:
    values: dict[str, Any] = {
        "enabled": True,
        "broker_host": "localhost",
        "broker_port": 1883,
        "username": None,
        "password": None,
        "client_id": "test-client",
    }
    values.update(overrides)
    return MQTTSettings(**values)


def robot_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "robot_id": "AMR-01",
        "robot_type": "AMR",
        "status": "moving",
        "battery_level": 61.5,
        "current_location": "Aisle 2",
        "current_task": "Move to: Transfer Station",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    payload.update(overrides)
    return payload


def deliver(service: MQTTService, topic: str, payload: Any) -> None:
    raw_payload = (
        payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
    )
    message = SimpleNamespace(topic=topic, payload=raw_payload)
    service._on_message(None, None, message)


def test_mqtt_configuration_reads_values_and_validates_ports() -> None:
    settings = load_mqtt_settings(
        {
            "MQTT_ENABLED": "yes",
            "MQTT_BROKER_HOST": "broker.local",
            "MQTT_BROKER_PORT": "1884",
            "MQTT_USERNAME": "robot",
            "MQTT_PASSWORD": "private",
            "MQTT_CLIENT_ID": "fleet-test",
        }
    )

    assert settings.enabled is True
    assert settings.broker_host == "broker.local"
    assert settings.broker_port == 1884
    assert settings.username == "robot"
    assert settings.password == "private"
    assert settings.client_id == "fleet-test"
    with pytest.raises(ValueError, match="between 1 and 65535"):
        load_mqtt_settings({"MQTT_BROKER_PORT": "65536"})
    with pytest.raises(ValueError, match="boolean"):
        load_mqtt_settings({"MQTT_ENABLED": "sometimes"})


def test_mqtt_status_route_is_truthful_and_does_not_expose_credentials(
    client: TestClient,
) -> None:
    response = client.get("/api/mqtt/status")

    assert response.status_code == 200
    assert response.json() == {
        "connected": False,
        "broker_host": "127.0.0.1",
        "broker_port": 1883,
        "client_id": "robotics-fleet-test",
        "subscribed_topics": [],
        "last_message_received": None,
        "last_message_published": None,
        "received_message_count": 0,
        "published_message_count": 0,
    }
    assert "password" not in response.json()


def test_valid_telemetry_and_status_are_persisted(client: TestClient) -> None:
    created = client.post(
        "/api/robots",
        json={
            "robot_code": "AMR-01",
            "robot_type": "AMR",
            "status": "idle",
            "battery_level": 90,
            "current_location": "Aisle 1",
        },
    )
    assert created.status_code == 201
    service: MQTTService = client.app.state.mqtt_service

    deliver(
        service,
        "warehouse/robots/AMR-01/telemetry",
        robot_payload(),
    )
    after_telemetry = client.get(f"/api/robots/{created.json()['id']}").json()
    assert after_telemetry["status"] == "moving"
    assert after_telemetry["battery_level"] == 61.5
    assert after_telemetry["current_location"] == "Aisle 2"
    assert after_telemetry["current_task"] == "Move to: Transfer Station"

    deliver(
        service,
        "warehouse/robots/AMR-01/status",
        {"robot_id": "AMR-01", "status": "charging"},
    )
    assert client.get(f"/api/robots/{created.json()['id']}").json()["status"] == (
        "charging"
    )
    status = client.get("/api/mqtt/status").json()
    assert status["received_message_count"] == 2
    assert status["last_message_received"] is not None
    logs = client.get("/api/logs?robot_id=AMR-01&component=MQTT").json()
    assert logs["total"] == 2
    assert {item["event_code"] for item in logs["items"]} == {
        "MQTT_TELEMETRY_RECEIVED",
        "MQTT_STATUS_RECEIVED",
    }


@pytest.mark.parametrize(
    "topic,payload",
    [
        ("warehouse/robots/AMR-01/telemetry", b"{bad json"),
        (
            "warehouse/robots/AMR-01/telemetry",
            robot_payload(battery_level=101),
        ),
        (
            "warehouse/robots/AMR-01/telemetry",
            robot_payload(status="unsupported"),
        ),
        (
            "warehouse/robots/AMR-01/telemetry",
            robot_payload(robot_id="AGV-01"),
        ),
        (
            "warehouse/robots/AMR-99/telemetry",
            robot_payload(robot_id="AMR-01"),
        ),
        (
            "warehouse/robots/AMR-01/telemetry",
            robot_payload(robot_type="AGV"),
        ),
    ],
)
def test_invalid_or_unknown_telemetry_is_ignored(
    client: TestClient, topic: str, payload: Any
) -> None:
    created = client.post(
        "/api/robots",
        json={
            "robot_code": "AMR-01",
            "robot_type": "AMR",
            "status": "idle",
            "battery_level": 90,
            "current_location": "Aisle 1",
        },
    )
    service: MQTTService = client.app.state.mqtt_service

    deliver(service, topic, payload)

    persisted = client.get(f"/api/robots/{created.json()['id']}").json()
    assert persisted["status"] == "idle"
    assert persisted["battery_level"] == 90
    assert persisted["current_location"] == "Aisle 1"


def test_missing_or_null_fields_preserve_existing_robot_data(
    client: TestClient,
) -> None:
    created = client.post(
        "/api/robots",
        json={
            "robot_code": "AMR-01",
            "robot_type": "AMR",
            "status": "idle",
            "battery_level": 90,
            "current_location": "Aisle 1",
            "current_task": "Keep this task",
        },
    )
    service: MQTTService = client.app.state.mqtt_service

    deliver(
        service,
        "warehouse/robots/AMR-01/telemetry",
        {
            "robot_id": "AMR-01",
            "status": "moving",
            "battery_level": None,
            "current_location": None,
        },
    )

    persisted = client.get(f"/api/robots/{created.json()['id']}").json()
    assert persisted["status"] == "moving"
    assert persisted["battery_level"] == 90
    assert persisted["current_location"] == "Aisle 1"
    assert persisted["current_task"] == "Keep this task"


def test_unknown_robot_is_not_created(client: TestClient) -> None:
    service: MQTTService = client.app.state.mqtt_service

    deliver(
        service,
        "warehouse/robots/AMR-01/telemetry",
        robot_payload(),
    )

    assert client.get("/api/robots").json() == []


class FakeMQTTClient:
    def __init__(self, *, loop_result: int = mqtt.MQTT_ERR_SUCCESS) -> None:
        self.loop_result = loop_result
        self.publish_result = mqtt.MQTT_ERR_SUCCESS
        self.publish_raises = False
        self.loop_start_calls = 0
        self.loop_stop_calls = 0
        self.disconnect_calls = 0
        self.subscriptions: list[str] = []
        self.published: list[tuple[str, str, int, bool]] = []
        self.on_connect: Any = None
        self.on_disconnect: Any = None
        self.on_message: Any = None
        self.on_publish: Any = None

    def username_pw_set(self, username: str | None, password: str | None) -> None:
        self.credentials = (username, password)

    def reconnect_delay_set(self, min_delay: int, max_delay: int) -> None:
        self.reconnect_delay = (min_delay, max_delay)

    def connect_async(self, host: str, port: int, keepalive: int) -> None:
        self.connection = (host, port, keepalive)

    def loop_start(self) -> int:
        self.loop_start_calls += 1
        return self.loop_result

    def loop_stop(self) -> None:
        self.loop_stop_calls += 1

    def disconnect(self) -> None:
        self.disconnect_calls += 1

    def subscribe(self, topic: str, qos: int) -> tuple[int, int]:
        self.subscriptions.append(topic)
        return mqtt.MQTT_ERR_SUCCESS, len(self.subscriptions)

    def publish(
        self, topic: str, payload: str, qos: int, retain: bool
    ) -> SimpleNamespace:
        if self.publish_raises:
            raise RuntimeError("publish failure")
        if self.publish_result == mqtt.MQTT_ERR_SUCCESS:
            self.published.append((topic, payload, qos, retain))
        return SimpleNamespace(rc=self.publish_result, mid=len(self.published))


def test_client_lifecycle_subscribes_publishes_and_stops(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeMQTTClient()
    monkeypatch.setattr("app.mqtt.service.mqtt.Client", lambda **_: fake)
    service: MQTTService = client.app.state.mqtt_service
    service._settings = mqtt_settings()

    assert service.start() is True
    assert service.start() is True
    assert fake.loop_start_calls == 1
    fake.on_connect(fake, None, None, 0, None)
    assert fake.subscriptions == [
        "warehouse/robots/+/telemetry",
        "warehouse/robots/+/status",
    ]

    state = {
        "robot_id": "AMR-01",
        "robot_type": "AMR",
        "status": "moving",
        "battery_level": 70,
        "current_location": "Aisle 1",
        "current_task": "Move to: Aisle 2",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    service.publish_robot_state(state, "idle")
    assert [item[0] for item in fake.published] == [
        "warehouse/robots/AMR-01/telemetry",
        "warehouse/robots/AMR-01/status",
        "warehouse/fleet/events",
    ]
    fake.on_publish(fake, None, 1, 0, None)
    assert service.status()["published_message_count"] == 1
    assert service.status()["last_message_published"] is not None

    service.stop()
    assert fake.disconnect_calls == 1
    assert fake.loop_stop_calls == 1
    assert service.status()["connected"] is False
    assert service.status()["subscribed_topics"] == []


def test_publish_failure_and_disconnected_publish_are_safe(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeMQTTClient()
    monkeypatch.setattr("app.mqtt.service.mqtt.Client", lambda **_: fake)
    service: MQTTService = client.app.state.mqtt_service
    service._settings = mqtt_settings()
    state = robot_payload()

    service.publish_robot_state(state, "idle")
    assert fake.published == []

    assert service.start() is True
    fake.on_connect(fake, None, None, 0, None)
    fake.publish_result = mqtt.MQTT_ERR_NO_CONN
    service.publish_robot_state(state, "idle")
    assert fake.published == []

    fake.publish_result = mqtt.MQTT_ERR_SUCCESS
    fake.publish_raises = True
    service.publish_robot_state(state, "idle")
    assert service.status()["published_message_count"] == 0
    service.stop()


def test_unavailable_broker_remains_disconnected_and_publish_is_skipped(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeMQTTClient()
    monkeypatch.setattr("app.mqtt.service.mqtt.Client", lambda **_: fake)
    service: MQTTService = client.app.state.mqtt_service
    service._settings = mqtt_settings()

    assert service.start() is True
    assert service.status()["connected"] is False
    service.publish_robot_state(robot_payload(), "idle")
    assert fake.published == []
    service.stop()


def test_client_construction_failure_is_reported_without_raising(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_client_creation(**_: Any) -> FakeMQTTClient:
        raise RuntimeError("client construction failure")

    monkeypatch.setattr(
        "app.mqtt.service.mqtt.Client", fail_client_creation
    )
    service: MQTTService = client.app.state.mqtt_service
    service._settings = mqtt_settings()

    assert service.start() is False
    assert service.status()["connected"] is False


def test_fastapi_lifespan_starts_and_stops_mqtt_client(
    database_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeMQTTClient()
    monkeypatch.setattr("app.mqtt.service.mqtt.Client", lambda **_: fake)
    application = create_app(
        database_engine=database_engine,
        simulation_interval_seconds=3600,
        mqtt_settings=mqtt_settings(),
    )

    with TestClient(application) as test_client:
        assert test_client.get("/health").status_code == 200
        assert application.state.mqtt_service.status()["connected"] is False
        assert fake.loop_start_calls == 1

    assert fake.disconnect_calls == 1
    assert fake.loop_stop_calls == 1


def test_client_startup_failure_does_not_escape_fastapi_startup(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeMQTTClient(loop_result=mqtt.MQTT_ERR_INVAL)
    monkeypatch.setattr("app.mqtt.service.mqtt.Client", lambda **_: fake)
    service: MQTTService = client.app.state.mqtt_service
    service._settings = mqtt_settings()

    assert service.start() is False
    assert service.status()["connected"] is False
    assert fake.loop_stop_calls == 1
    assert service.start() is False
