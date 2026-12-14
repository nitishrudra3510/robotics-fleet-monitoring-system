from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine

from app.core.config import MQTTSettings
from app.main import create_app
from app.models.alert import Alert
from app.models.plc import PLCFault, PLCState, TransferEvent
from app.models.robot import Robot
from app.simulator.service import simulate_tick


def create_agv(
    client: TestClient,
    robot_code: str = "AGV-01",
    location: str = "Transfer Station",
    status: str = "idle",
    task: str | None = None,
) -> dict[str, Any]:
    response = client.post(
        "/api/robots",
        json={
            "robot_code": robot_code,
            "robot_type": "AGV",
            "status": status,
            "battery_level": 90,
            "current_location": location,
            "current_task": task,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_plc_default_state_and_conveyor_interlocks(client: TestClient) -> None:
    plc = client.get("/api/plc/status")
    conveyor = client.get("/api/plc/conveyor")

    assert plc.status_code == 200
    assert plc.json()["plc_code"] == "OMRON-PLC-01"
    assert plc.json()["connected"] is True
    assert plc.json()["mode"] == "AUTO"
    assert plc.json()["health"] == "ONLINE"
    assert plc.json()["conveyor_motor_state"] == "STOPPED"
    assert plc.json()["conveyor_sensor_state"] == "CLEAR"
    assert plc.json()["emergency_stop_active"] is False
    assert plc.json()["transfer_station_ready"] is True
    assert plc.json()["manual_reset_required"] is False
    assert plc.json()["plc_ready"] is False
    assert plc.json()["sensor_tote_present"] is False
    assert conveyor.status_code == 200
    assert conveyor.json()["can_start"] is True
    assert conveyor.json()["plc_ready"] is False
    assert conveyor.json()["sensor_tote_present"] is False
    assert conveyor.json()["interlock_reasons"] == []


def test_conveyor_start_and_stop_update_plc_ready(client: TestClient) -> None:
    started = client.post("/api/plc/conveyor/start")

    assert started.status_code == 200
    assert started.json()["motor_state"] == "RUNNING"
    assert started.json()["plc_ready"] is True
    assert client.get("/api/plc/status").json()["plc_ready"] is True

    stopped = client.post("/api/plc/conveyor/stop")

    assert stopped.status_code == 200
    assert stopped.json()["motor_state"] == "STOPPED"
    assert stopped.json()["plc_ready"] is False
    assert client.get("/api/plc/status").json()["plc_ready"] is False


@pytest.mark.parametrize(
    ("motor_state", "tote_present", "emergency_stop_active", "expected_ready"),
    [
        ("STOPPED", False, False, False),
        ("RUNNING", False, False, True),
        ("RUNNING", True, False, False),
        ("RUNNING", False, True, False),
    ],
)
def test_plc_ready_matches_assignment_expression(
    client: TestClient,
    test_app,
    motor_state: str,
    tote_present: bool,
    emergency_stop_active: bool,
    expected_ready: bool,
) -> None:
    with test_app.state.session_factory() as session:
        state = session.get(PLCState, 1)
        state.conveyor_motor_state = motor_state
        state.sensor_tote_present = tote_present
        state.emergency_stop_active = emergency_stop_active
        session.commit()

    plc = client.get("/api/plc/status").json()
    conveyor = client.get("/api/plc/conveyor").json()

    assert plc["plc_ready"] is expected_ready
    assert conveyor["plc_ready"] is expected_ready


def test_mode_changes_stop_conveyor_and_auto_does_not_restart(
    client: TestClient,
) -> None:
    assert client.post("/api/plc/conveyor/start").status_code == 200

    manual = client.post("/api/plc/mode", json={"mode": "MANUAL"})
    assert manual.status_code == 200
    assert manual.json()["mode"] == "MANUAL"
    assert manual.json()["conveyor_motor_state"] == "STOPPED"
    assert client.post("/api/plc/conveyor/start").status_code == 409

    stopped = client.post("/api/plc/mode", json={"mode": "STOPPED"})
    assert stopped.status_code == 200
    automatic = client.post("/api/plc/mode", json={"mode": "AUTO"})
    assert automatic.status_code == 200
    assert automatic.json()["conveyor_motor_state"] == "STOPPED"
    assert client.post("/api/plc/conveyor/start").json()["motor_state"] == "RUNNING"
    assert client.post("/api/plc/conveyor/stop").json()["motor_state"] == "STOPPED"


def test_emergency_stop_latches_and_requires_reset_and_explicit_start(
    client: TestClient,
) -> None:
    assert client.post("/api/plc/conveyor/start").status_code == 200

    activated = client.post("/api/plc/emergency-stop")
    assert activated.status_code == 200
    assert activated.json()["emergency_stop_active"] is True
    assert activated.json()["conveyor_motor_state"] == "STOPPED"
    assert activated.json()["health"] == "FAULT"
    assert activated.json()["manual_reset_required"] is True
    assert client.post("/api/plc/reset").status_code == 409

    released = client.post(
        "/api/plc/emergency-stop", json={"active": False}
    )
    assert released.status_code == 200
    assert released.json()["emergency_stop_active"] is False
    assert released.json()["conveyor_motor_state"] == "STOPPED"
    assert client.post("/api/plc/conveyor/start").status_code == 409

    reset = client.post("/api/plc/reset")
    assert reset.status_code == 200
    assert reset.json()["manual_reset_required"] is False
    assert reset.json()["health"] == "ONLINE"
    assert reset.json()["conveyor_motor_state"] == "STOPPED"
    assert client.post("/api/plc/conveyor/start").json()["motor_state"] == "RUNNING"

    active_faults = client.get("/api/plc/faults?active_only=true").json()
    assert active_faults == []
    alerts = client.get("/api/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["category"] == "plc:E_STOP_ACTIVE"
    assert alerts[0]["status"] == "resolved"


def test_offline_fault_is_deduplicated_and_recovery_needs_manual_reset(
    client: TestClient,
) -> None:
    body = {"fault_code": "PLC_OFFLINE", "active": True}
    first = client.post("/api/plc/faults", json=body)
    duplicate = client.post("/api/plc/faults", json=body)

    assert first.status_code == 200
    assert first.json()["connected"] is False
    assert first.json()["health"] == "OFFLINE"
    assert first.json()["conveyor_motor_state"] == "STOPPED"
    assert duplicate.status_code == 200
    assert len(client.get("/api/plc/faults?active_only=true").json()) == 1
    alerts = client.get("/api/alerts").json()
    assert len(alerts) == 1
    assert client.post("/api/plc/conveyor/start").status_code == 409

    recovered = client.post(
        "/api/plc/faults",
        json={"fault_code": "PLC_OFFLINE", "active": False},
    )
    assert recovered.status_code == 200
    assert recovered.json()["connected"] is True
    assert recovered.json()["health"] == "ONLINE"
    assert recovered.json()["manual_reset_required"] is True
    assert recovered.json()["conveyor_motor_state"] == "STOPPED"
    assert client.post("/api/plc/conveyor/start").status_code == 409

    reset = client.post("/api/plc/reset")
    assert reset.status_code == 200
    assert reset.json()["current_fault"] is None
    assert client.post("/api/plc/conveyor/start").status_code == 200

    fault_history = client.get("/api/plc/faults").json()
    assert len(fault_history) == 1
    assert fault_history[0]["active"] is False
    assert fault_history[0]["cleared_at"] is not None
    resolved_alert = client.get("/api/alerts").json()[0]
    assert resolved_alert["status"] == "resolved"
    assert resolved_alert["resolved_at"] is not None


def test_sensor_fault_interlock_prevents_unsafe_restart(client: TestClient) -> None:
    client.post("/api/plc/conveyor/start")
    faulted = client.post(
        "/api/plc/faults",
        json={"fault_code": "SENSOR_FAULT", "active": True},
    )
    assert faulted.json()["health"] == "FAULT"
    assert faulted.json()["conveyor_motor_state"] == "STOPPED"
    assert faulted.json()["conveyor_sensor_state"] == "FAULT"
    plc_faulted = client.get("/api/plc/status").json()
    conveyor_faulted = client.get("/api/plc/conveyor").json()
    assert (
        plc_faulted["conveyor_sensor_state"]
        == conveyor_faulted["sensor_state"]
    )
    assert conveyor_faulted["can_start"] is False
    active_faults = client.get("/api/plc/faults?active_only=true").json()
    assert any(fault["fault_code"] == "SENSOR_FAULT" for fault in active_faults)
    assert client.post("/api/plc/conveyor/start").status_code == 409

    cleared = client.post(
        "/api/plc/faults",
        json={"fault_code": "SENSOR_FAULT", "active": False},
    )
    assert cleared.status_code == 200
    assert cleared.json()["conveyor_sensor_state"] == "CLEAR"
    assert cleared.json()["conveyor_motor_state"] == "STOPPED"
    assert cleared.json()["manual_reset_required"] is True
    plc_cleared = client.get("/api/plc/status").json()
    conveyor_cleared = client.get("/api/plc/conveyor").json()
    assert (
        plc_cleared["conveyor_sensor_state"]
        == conveyor_cleared["sensor_state"]
        == "CLEAR"
    )
    assert plc_cleared["manual_reset_required"] is True
    assert conveyor_cleared["can_start"] is False
    assert conveyor_cleared["motor_state"] == "STOPPED"
    fault_history = client.get("/api/plc/faults").json()
    sensor_fault = next(
        fault for fault in fault_history if fault["fault_code"] == "SENSOR_FAULT"
    )
    assert sensor_fault["active"] is False
    assert sensor_fault["cleared_at"] is not None

    reset = client.post("/api/plc/reset")
    assert reset.status_code == 200
    plc_reset = client.get("/api/plc/status").json()
    conveyor_reset = client.get("/api/plc/conveyor").json()
    assert (
        plc_reset["conveyor_sensor_state"]
        == conveyor_reset["sensor_state"]
        == "CLEAR"
    )
    assert plc_reset["manual_reset_required"] is False
    assert (
        plc_reset["conveyor_motor_state"]
        == conveyor_reset["motor_state"]
        == "STOPPED"
    )
    assert conveyor_reset["can_start"] is True
    assert client.post("/api/plc/conveyor/start").json()["motor_state"] == "RUNNING"


def test_transfer_rejection_and_recovery_preserve_alert_history(
    client: TestClient,
) -> None:
    agv = create_agv(client)
    client.post("/api/plc/conveyor/start")
    client.post(
        "/api/plc/faults",
        json={
            "fault_code": "TRANSFER_STATION_UNAVAILABLE",
            "active": True,
        },
    )

    rejected = client.post(
        "/api/plc/transfers",
        json={"agv_code": agv["robot_code"], "tote_code": "TOTE-REJECT-01"},
    )
    assert rejected.status_code == 409
    assert "Transfer station is unavailable" in rejected.json()["detail"]
    rejected_event = client.get("/api/plc/transfers").json()[0]
    assert rejected_event["status"] == "REJECTED"
    assert rejected_event["accepted"] is False
    assert rejected_event["reason"] == "Transfer station is unavailable."

    alerts = client.get("/api/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["status"] == "open"

    client.post(
        "/api/plc/faults",
        json={
            "fault_code": "TRANSFER_STATION_UNAVAILABLE",
            "active": False,
        },
    )
    accepted = client.post(
        "/api/plc/transfers",
        json={"agv_code": agv["robot_code"], "tote_code": "TOTE-OK-01"},
    )
    assert accepted.status_code == 201
    assert accepted.json()["accepted"] is True
    assert accepted.json()["status"] == "COMPLETED"
    assert accepted.json()["completed_at"] is not None

    history = client.get("/api/plc/transfers?agv_code=AGV-01").json()
    assert [event["status"] for event in history] == ["COMPLETED", "REJECTED"]
    conveyor = client.get("/api/plc/conveyor").json()
    assert conveyor["sensor_state"] == "CLEAR"
    assert conveyor["transfer_station_ready"] is True
    alerts = client.get("/api/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["status"] == "resolved"


def test_agv_simulation_records_success_and_does_not_claim_rejected_delivery(
    client: TestClient,
    test_app,
) -> None:
    arriving = create_agv(
        client,
        robot_code="AGV-01",
        location="Aisle 4",
        status="moving",
        task="Move to: Transfer Station",
    )
    client.post("/api/plc/conveyor/start")
    tick_count = simulate_tick(
        test_app.state.session_factory,
        test_app.state.mqtt_service.publish_robot_state,
        test_app.state.plc_service.simulate_agv_arrival,
        test_app.state.plc_service.publish_simulated_transfer,
    )

    delivered = client.get(f"/api/robots/{arriving['id']}").json()
    assert tick_count == 1
    assert delivered["robot_type"] == "AGV"
    assert delivered["status"] == "idle"
    assert delivered["current_location"] == "Transfer Station"
    assert delivered["current_task"] is None
    assert delivered["battery_level"] == 88
    assert client.get("/api/plc/transfers").json()[0]["accepted"] is True

    blocked = create_agv(
        client,
        robot_code="AGV-02",
        location="Aisle 3",
        status="moving",
        task="Move to: Transfer Station",
    )
    client.post(
        "/api/plc/faults",
        json={
            "fault_code": "TRANSFER_STATION_UNAVAILABLE",
            "active": True,
        },
    )
    simulate_tick(
        test_app.state.session_factory,
        test_app.state.mqtt_service.publish_robot_state,
        test_app.state.plc_service.simulate_agv_arrival,
        test_app.state.plc_service.publish_simulated_transfer,
    )
    not_delivered = client.get(f"/api/robots/{blocked['id']}").json()
    assert not_delivered["status"] == "error"
    assert not_delivered["current_location"] == "Aisle 3"
    assert not_delivered["current_task"].startswith("Transfer rejected:")
    assert not_delivered["battery_level"] == blocked["battery_level"]
    assert client.get("/api/plc/transfers").json()[0]["accepted"] is False


def test_waiting_agvs_remain_blocked_until_plc_ready(
    client: TestClient,
    test_app,
) -> None:
    client.post("/api/fleet/initialize")
    simulate_tick(
        test_app.state.session_factory,
        test_app.state.mqtt_service.publish_robot_state,
        test_app.state.plc_service.simulate_agv_arrival,
        test_app.state.plc_service.publish_simulated_transfer,
    )

    waiting = {
        robot["robot_code"]: robot
        for robot in client.get("/api/robots?robot_type=AGV").json()
    }
    assert all(
        robot["status"] == "idle"
        and robot["current_location"] == "Transfer Station"
        and robot["current_task"] == "Waiting for PLC_READY"
        for robot in waiting.values()
    )
    assert client.get("/api/plc/transfers").json() == []

    started = client.post("/api/plc/conveyor/start")
    assert started.status_code == 200
    assert started.json()["plc_ready"] is True
    simulate_tick(
        test_app.state.session_factory,
        test_app.state.mqtt_service.publish_robot_state,
        test_app.state.plc_service.simulate_agv_arrival,
        test_app.state.plc_service.publish_simulated_transfer,
    )

    transfers = client.get("/api/plc/transfers").json()
    assert {event["agv_code"] for event in transfers} == {"AGV-01", "AGV-02"}
    assert all(event["accepted"] is True for event in transfers)
    completed = {
        robot["robot_code"]: robot
        for robot in client.get("/api/robots?robot_type=AGV").json()
    }
    assert all(robot["current_task"] is None for robot in completed.values())


def test_agv_arrival_waits_without_creating_rejected_transfer(
    client: TestClient,
    test_app,
) -> None:
    agv = create_agv(
        client,
        location="Aisle 4",
        status="moving",
        task="Move to: Transfer Station",
    )

    simulate_tick(
        test_app.state.session_factory,
        test_app.state.mqtt_service.publish_robot_state,
        test_app.state.plc_service.simulate_agv_arrival,
        test_app.state.plc_service.publish_simulated_transfer,
    )

    waiting = client.get(f"/api/robots/{agv['id']}").json()
    assert waiting["status"] == "idle"
    assert waiting["current_location"] == "Transfer Station"
    assert waiting["current_task"] == "Waiting for PLC_READY"
    assert client.get("/api/plc/transfers").json() == []

    assert client.post("/api/plc/conveyor/start").json()["plc_ready"] is True
    simulate_tick(
        test_app.state.session_factory,
        test_app.state.mqtt_service.publish_robot_state,
        test_app.state.plc_service.simulate_agv_arrival,
        test_app.state.plc_service.publish_simulated_transfer,
    )

    transfers = client.get("/api/plc/transfers").json()
    assert len(transfers) == 1
    assert transfers[0]["agv_code"] == "AGV-01"
    assert transfers[0]["accepted"] is True
    assert client.get(f"/api/robots/{agv['id']}").json()["current_task"] is None


def test_tote_present_blocks_plc_ready_and_conveyor_start(
    client: TestClient,
    test_app,
) -> None:
    with test_app.state.session_factory() as session:
        state = session.get(PLCState, 1)
        state.conveyor_motor_state = "RUNNING"
        state.sensor_tote_present = True
        session.commit()

    plc = client.get("/api/plc/status").json()
    conveyor = client.get("/api/plc/conveyor").json()

    assert plc["plc_ready"] is False
    assert plc["sensor_tote_present"] is True
    assert plc["conveyor_sensor_state"] == "BLOCKED"
    assert conveyor["plc_ready"] is False
    assert conveyor["sensor_tote_present"] is True
    assert conveyor["sensor_state"] == "BLOCKED"
    assert "conveyor sensor detects a tote" in conveyor["interlock_reasons"]
    assert client.post("/api/plc/conveyor/start").status_code == 409


def test_reset_does_not_bypass_tote_interlock(client: TestClient, test_app) -> None:
    with test_app.state.session_factory() as session:
        state = session.get(PLCState, 1)
        state.sensor_tote_present = True
        state.manual_reset_required = True
        session.commit()

    reset = client.post("/api/plc/reset")

    assert reset.status_code == 200
    assert reset.json()["manual_reset_required"] is False
    assert reset.json()["conveyor_motor_state"] == "STOPPED"
    assert reset.json()["plc_ready"] is False
    conveyor = client.get("/api/plc/conveyor").json()
    assert conveyor["can_start"] is False
    assert "conveyor sensor detects a tote" in conveyor["interlock_reasons"]
    assert client.post("/api/plc/conveyor/start").status_code == 409


def test_plc_api_validation_and_missing_agv_responses(client: TestClient) -> None:
    assert client.post(
        "/api/plc/mode", json={"mode": "AUTOMATIC"}
    ).status_code == 422
    assert client.post(
        "/api/plc/faults",
        json={"fault_code": "UNKNOWN_FAULT", "active": True},
    ).status_code == 422
    assert client.post(
        "/api/plc/transfers",
        json={"agv_code": "AMR-01", "tote_code": "TOTE-01"},
    ).status_code == 422
    assert client.post(
        "/api/plc/transfers",
        json={"agv_code": "AGV-01", "tote_code": "TOTE-01"},
    ).status_code == 404
    assert client.get("/api/plc/transfers?limit=0").status_code == 422
    assert client.get("/api/plc/faults?active_only=true").status_code == 200


def test_plc_state_and_fault_history_persist_across_app_lifespans(
    database_engine: Engine,
) -> None:
    settings = MQTTSettings(
        enabled=False,
        broker_host="127.0.0.1",
        broker_port=1883,
        username=None,
        password=None,
        client_id="plc-persistence-test",
    )
    first_app = create_app(
        database_engine=database_engine,
        mqtt_settings=settings,
        simulation_interval_seconds=3600,
    )
    with TestClient(first_app) as first_client:
        first_client.post(
            "/api/plc/faults",
            json={"fault_code": "PLC_FAULT", "active": True},
        )

    second_app = create_app(
        database_engine=database_engine,
        mqtt_settings=settings,
        simulation_interval_seconds=3600,
    )
    with TestClient(second_app) as second_client:
        persisted = second_client.get("/api/plc/status").json()
        faults = second_client.get("/api/plc/faults").json()
        alerts = second_client.get("/api/alerts").json()

    assert persisted["health"] == "FAULT"
    assert persisted["current_fault"] == "PLC_FAULT"
    assert persisted["manual_reset_required"] is True
    assert len(faults) == 1
    assert faults[0]["active"] is True
    assert len(alerts) == 1
    assert alerts[0]["status"] == "open"


class FakePublisher:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def publish(
        self, topic: str, payload: str, qos: int, retain: bool
    ) -> SimpleNamespace:
        self.messages.append((topic, payload))
        return SimpleNamespace(rc=0, mid=len(self.messages))

    def disconnect(self) -> None:
        pass

    def loop_stop(self) -> None:
        pass


def test_plc_publishes_topics_through_existing_mqtt_client(
    client: TestClient,
) -> None:
    publisher = FakePublisher()
    mqtt_service = client.app.state.mqtt_service
    mqtt_service._client = publisher
    mqtt_service._connected = True

    response = client.post("/api/plc/conveyor/start")

    assert response.status_code == 200
    topics = [topic for topic, _ in publisher.messages]
    assert topics == [
        "warehouse/plc/status",
        "warehouse/conveyor/status",
        "warehouse/plc/events",
    ]
    assert client.get("/api/mqtt/status").json()["connected"] is True
    assert client.post("/api/plc/conveyor/stop").status_code == 200
    with pytest.raises(ValueError, match="Unsupported PLC MQTT topic"):
        mqtt_service.publish_plc_event("warehouse/other/topic", {})


def test_plc_mqtt_disabled_does_not_block_control_or_change_existing_records(
    client: TestClient, database_engine: Engine
) -> None:
    before = len(client.get("/api/robots").json())

    response = client.post("/api/plc/conveyor/start")

    assert response.status_code == 200
    assert len(client.get("/api/robots").json()) == before
    assert client.get("/api/mqtt/status").json()["connected"] is False
    with client.app.state.session_factory() as session:
        assert session.get(PLCState, 1) is not None
        assert session.scalars(select(PLCFault)).all() == []
        assert session.scalars(select(TransferEvent)).all() == []
        assert session.scalars(select(Alert)).all() == []
        assert session.scalars(select(Robot)).all() == []

