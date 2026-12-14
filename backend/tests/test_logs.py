from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.simulator.service import simulate_tick


def create_robot(
    client: TestClient,
    robot_code: str = "AMR-01",
    robot_type: str = "AMR",
    **overrides: Any,
) -> dict[str, Any]:
    payload = {
        "robot_code": robot_code,
        "robot_type": robot_type,
        "status": "idle",
        "battery_level": 80,
        "current_location": "Aisle 2",
    }
    payload.update(overrides)
    response = client.post("/api/robots", json=payload)
    assert response.status_code == 201
    return response.json()


def create_log(
    client: TestClient,
    *,
    event_code: str = "NAVIGATION_ROUTE_BLOCKED",
    severity: str = "WARNING",
    component: str = "navigation",
    timestamp: datetime | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    payload = {
        "robot_id": "AMR-01",
        "severity": severity,
        "component": component,
        "event_code": event_code,
        "message": f"Observed event {event_code}",
        "timestamp": (timestamp or datetime.now(timezone.utc)).isoformat(),
    }
    payload.update(overrides)
    response = client.post("/api/logs", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_log_ingestion_filtering_pagination_summary_and_detail(
    client: TestClient,
) -> None:
    create_robot(client)
    older = datetime.now(timezone.utc) - timedelta(minutes=10)
    first = create_log(
        client,
        timestamp=older,
        event_code="NAVIGATION_ROUTE_BLOCKED",
        severity="WARNING",
        component="navigation",
        location="Aisle 2",
        metadata={"route_id": "route-22"},
    )
    second = create_log(
        client,
        event_code="BATTERY_LEVEL_LOW",
        severity="ERROR",
        component="battery",
    )
    create_log(client, robot_id=None, robot_type=None, event_code="PLC_HEALTH_OK",
    severity="INFO",
    component="PLC",
    timestamp=older - timedelta(minutes=10),
    )

    all_logs = client.get("/api/logs?limit=2&offset=0").json()
    assert all_logs["total"] == 3
    assert all_logs["limit"] == 2
    assert all_logs["offset"] == 0
    assert [item["id"] for item in all_logs["items"]] == [
        second["id"],
        first["id"],
    ]
    parsed_timestamp = datetime.fromisoformat(
        all_logs["items"][1]["timestamp"].replace("Z", "+00:00")
    )
    assert parsed_timestamp.utcoffset() == timedelta(0)
    assert all_logs["items"][1]["metadata"] == {"route_id": "route-22"}

    filtered = client.get(
        "/api/logs",
        params={
            "robot_id": "AMR-01",
            "severity": "WARNING",
            "component": "navigation",
            "event_code": "NAVIGATION_ROUTE_BLOCKED",
            "start_time": (older - timedelta(seconds=1)).isoformat(),
            "end_time": (older + timedelta(seconds=1)).isoformat(),
        },
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == first["id"]
    assert client.get("/api/logs?search=BATTERY").json()["total"] == 1
    assert client.get("/api/logs/robots/AMR-01?limit=1").json()["total"] == 2
    assert client.get("/api/logs/robots/AMR-99").status_code == 404

    summary = client.get("/api/logs/summary").json()
    assert summary["total"] == 3
    assert summary["by_severity"] == {
        "DEBUG": 0,
        "INFO": 1,
        "WARNING": 1,
        "ERROR": 1,
        "CRITICAL": 0,
    }
    assert summary["by_component"] == {
        "PLC": 1,
        "battery": 1,
        "navigation": 1,
    }
    assert summary["latest_timestamp"] is not None
    assert client.get(f"/api/logs/{first['id']}").json()["id"] == first["id"]
    assert client.get("/api/logs/999").status_code == 404


def test_log_validation_rejects_bad_robot_time_component_and_secrets(
    client: TestClient,
) -> None:
    create_robot(client)
    base = {
        "robot_id": "AMR-01",
        "severity": "INFO",
        "component": "navigation",
        "event_code": "NAVIGATION_CHECK",
        "message": "Navigation check completed",
    }
    assert client.post(
        "/api/logs", json={**base, "robot_id": "AMR-99"}
    ).status_code == 404
    assert client.post(
        "/api/logs", json={**base, "robot_type": "AGV"}
    ).status_code == 422
    assert client.post(
        "/api/logs", json={**base, "component": "unknown"}
    ).status_code == 422
    assert client.post(
        "/api/logs", json={**base, "timestamp": "2026-12-12T10:00:00"}
    ).status_code == 422
    assert client.post(
        "/api/logs", json={**base, "message": "token=abc123"}
    ).status_code == 422
    assert client.post(
        "/api/logs", json={**base, "metadata": {"nested": {"password": "no"}}}
    ).status_code == 422
    assert client.get("/api/logs?limit=201").status_code == 422
    assert client.get("/api/logs?offset=-1").status_code == 422
    assert client.get(
        "/api/logs?start_time=2026-12-13T00:00:00%2B00:00"
        "&end_time=2026-12-12T00:00:00%2B00:00"
    ).status_code == 422


def test_amr07_obstruction_requires_observed_robot_recovery_and_deduplicates_alerts(
    client: TestClient,
) -> None:
    client.post("/api/fleet/initialize")
    robots_before = client.get("/api/robots").json()
    target = next(robot for robot in robots_before if robot["robot_code"] == "AMR-07")

    activated = client.post("/api/troubleshooting/scenarios/amr07-obstruction/activate")
    repeated = client.post("/api/troubleshooting/scenarios/amr07-obstruction/activate")
    assert activated.status_code == repeated.status_code == 200
    assert activated.json()["id"] == repeated.json()["id"]
    assert activated.json()["robot_id"] == "AMR-07"
    assert activated.json()["location"] == target["current_location"]
    assert activated.json()["current_robot_status"] == "error"
    assert activated.json()["latest_events"][0]["event_code"] == (
        "NAVIGATION_OBSTRUCTION_DETECTED"
    )
    assert activated.json()["related_alerts"][0]["category"] == (
        "troubleshooting:NAVIGATION_OBSTRUCTION"
    )
    assert activated.json()["suggested_checks"]
    assert client.post(
        f"/api/troubleshooting/incidents/{activated.json()['id']}/recover"
    ).status_code == 409
    assert client.get("/api/alerts").json()[0]["category"] == (
        "troubleshooting:NAVIGATION_OBSTRUCTION"
    )
    assert len(client.get("/api/alerts").json()) == 1

    investigation = client.post(
        f"/api/troubleshooting/incidents/{activated.json()['id']}/investigation",
        json={"outcome": "Aisle clearance restored and route checked by operator."},
    )
    assert investigation.status_code == 200
    assert investigation.json()["current_robot_status"] == "error"

    updated = {
        "robot_code": target["robot_code"],
        "robot_type": target["robot_type"],
        "status": "idle",
        "battery_level": target["battery_level"],
        "current_location": target["current_location"],
        "current_task": None,
    }
    assert client.put(f"/api/robots/{target['id']}", json=updated).status_code == 200
    recovered = client.post(
        f"/api/troubleshooting/incidents/{activated.json()['id']}/recover"
    )
    assert recovered.status_code == 200
    assert recovered.json()["status"] == "resolved"
    assert recovered.json()["current_robot_status"] == "idle"
    assert client.get("/api/fleet/summary").json()["total_robots"] == 14
    alerts = client.get("/api/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["status"] == "resolved"


def test_communication_scenario_is_robot_scoped_and_does_not_fake_broker_state(
    client: TestClient,
) -> None:
    create_robot(client, robot_code="AMR-01")
    create_robot(client, robot_code="AMR-02")
    original = client.get("/api/robots").json()

    activated = client.post(
        "/api/troubleshooting/scenarios/communication-loss/activate",
        json={"robot_id": "AMR-01"},
    )
    duplicate = client.post(
        "/api/troubleshooting/scenarios/communication-loss/activate",
        json={"robot_id": "AMR-01"},
    )
    assert activated.status_code == duplicate.status_code == 200
    assert activated.json()["id"] == duplicate.json()["id"]
    assert activated.json()["details"]["mqtt_broker_state_changed"] is False
    assert client.get("/api/mqtt/status").json()["connected"] is False
    assert client.get("/api/robots").json() == original
    assert client.get("/api/logs?robot_id=AMR-01").json()["total"] == 1
    assert client.get("/api/logs?robot_id=AMR-02").json()["total"] == 0

    recovered = client.post(
        f"/api/troubleshooting/incidents/{activated.json()['id']}/recover"
    )
    assert recovered.status_code == 200
    assert recovered.json()["status"] == "resolved"
    assert client.get("/api/mqtt/status").json()["connected"] is False


def test_low_battery_scenario_changes_only_selected_robot_and_waits_for_reading(
    client: TestClient,
) -> None:
    client.post("/api/fleet/initialize")
    robots = client.get("/api/robots").json()
    before = {robot["robot_code"]: robot for robot in robots}
    response = client.post(
        "/api/troubleshooting/scenarios/low-battery/activate",
        json={"robot_id": "AMR-07", "battery_level": 18, "threshold": 20},
    )
    incident = response.json()
    current = {robot["robot_code"]: robot for robot in client.get("/api/robots").json()}

    assert response.status_code == 200
    assert current["AMR-07"]["battery_level"] == 18
    assert current["AMR-02"] == before["AMR-02"]
    assert incident["battery_threshold"] == 20
    assert incident["latest_events"][0]["event_code"] == (
        "LOW_BATTERY_THRESHOLD_BREACHED"
    )
    assert client.post(
        f"/api/troubleshooting/incidents/{incident['id']}/recover"
    ).status_code == 409

    recovered_robot = current["AMR-07"]
    recovered_robot.update(battery_level=20)
    update = {
        key: recovered_robot[key]
        for key in (
            "robot_code",
            "robot_type",
            "status",
            "battery_level",
            "current_location",
            "current_task",
        )
    }
    client.put(f"/api/robots/{recovered_robot['id']}", json=update)
    assert client.post(
        f"/api/troubleshooting/incidents/{incident['id']}/recover"
    ).json()["status"] == "resolved"
    assert len(client.get("/api/alerts").json()) == 1


def test_amr07_localization_requires_observed_recovery_and_deduplicates_alert(
    client: TestClient,
) -> None:
    client.post("/api/fleet/initialize")
    target = next(
        robot
        for robot in client.get("/api/robots").json()
        if robot["robot_code"] == "AMR-07"
    )
    activated = client.post(
        "/api/troubleshooting/scenarios/amr07-localization/activate"
    )
    repeated = client.post(
        "/api/troubleshooting/scenarios/amr07-localization/activate"
    )

    assert activated.status_code == repeated.status_code == 200
    assert activated.json()["id"] == repeated.json()["id"]
    assert activated.json()["latest_events"][0]["event_code"] == (
        "AMR_LOCALIZATION_UNCERTAINTY"
    )
    assert activated.json()["details"]["localization_score"] == 0.41
    assert activated.json()["details"]["localization_threshold"] == 0.55
    assert activated.json()["details"]["lidar_beams_outside_map_percent"] == 38
    assert activated.json()["related_alerts"][0]["category"] == (
        "troubleshooting:LOCALIZATION_LOST"
    )
    assert client.post(
        f"/api/troubleshooting/incidents/{activated.json()['id']}/recover"
    ).status_code == 409
    assert len(client.get("/api/alerts").json()) == 1

    restored = {
        "robot_code": target["robot_code"],
        "robot_type": target["robot_type"],
        "status": "idle",
        "battery_level": target["battery_level"],
        "current_location": target["current_location"],
        "current_task": None,
    }
    assert client.put(
        f"/api/robots/{target['id']}", json=restored
    ).status_code == 200
    recovered = client.post(
        f"/api/troubleshooting/incidents/{activated.json()['id']}/recover"
    )
    assert recovered.status_code == 200
    assert recovered.json()["status"] == "resolved"
    assert recovered.json()["current_robot_status"] == "idle"


def test_communication_scenario_records_rssi_and_keepalive(
    client: TestClient,
) -> None:
    create_robot(client, robot_code="AMR-04")

    activated = client.post(
        "/api/troubleshooting/scenarios/communication-loss/activate",
        json={
            "robot_id": "AMR-04",
            "rssi_dbm": -79,
            "keepalive_seconds": 60,
        },
    )

    assert activated.status_code == 200
    assert activated.json()["details"]["rssi_dbm"] == -79
    assert activated.json()["details"]["keepalive_seconds"] == 60
    assert "-79.0 dBm" in activated.json()["latest_events"][0]["message"]
    assert "60 seconds" in activated.json()["latest_events"][0]["message"]
    assert client.get("/api/mqtt/status").json()["connected"] is False


def test_plc_scenario_uses_existing_interlocks_and_requires_reset(
    client: TestClient,
) -> None:
    assert client.post("/api/plc/conveyor/start").status_code == 200
    activated = client.post(
        "/api/troubleshooting/scenarios/plc-fault/activate",
        json={"fault_code": "SENSOR_FAULT"},
    )
    incident_id = activated.json()["id"]
    repeated = client.post(
        "/api/troubleshooting/scenarios/plc-fault/activate",
        json={"fault_code": "SENSOR_FAULT"},
    )
    assert activated.status_code == repeated.status_code == 200
    assert repeated.json()["id"] == incident_id
    assert client.get("/api/plc/status").json()["conveyor_sensor_state"] == "FAULT"
    assert client.post("/api/plc/conveyor/start").status_code == 409

    pending = client.post(f"/api/troubleshooting/incidents/{incident_id}/recover")
    assert pending.status_code == 200
    assert pending.json()["status"] == "recovery_pending"
    assert client.get("/api/plc/status").json()["conveyor_sensor_state"] == "CLEAR"
    assert client.get("/api/plc/status").json()["manual_reset_required"] is True
    assert client.get("/api/plc/conveyor").json()["motor_state"] == "STOPPED"

    reset = client.post("/api/plc/reset")
    assert reset.status_code == 200
    assert reset.json()["conveyor_motor_state"] == "STOPPED"
    recovered = client.post(f"/api/troubleshooting/incidents/{incident_id}/recover")
    assert recovered.status_code == 200
    assert recovered.json()["status"] == "resolved"
    assert client.get("/api/plc/conveyor").json()["motor_state"] == "STOPPED"
    alerts = client.get("/api/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["status"] == "resolved"


def test_simulator_logs_only_status_transitions(client: TestClient, test_app) -> None:
    client.post("/api/robots", json={
        "robot_code": "AMR-SIM-01",
        "robot_type": "AMR",
        "status": "idle",
        "battery_level": 80,
        "current_location": "Aisle 1",
    })
    simulate_tick(test_app.state.session_factory)
    first_count = client.get("/api/logs?robot_id=AMR-SIM-01").json()["total"]
    simulate_tick(test_app.state.session_factory)
    second = client.get("/api/logs?robot_id=AMR-SIM-01").json()

    assert first_count == 1
    assert second["total"] == 2
    assert {item["event_code"] for item in second["items"]} == {
        "ROBOT_STATUS_MOVING",
        "ROBOT_STATUS_IDLE",
    }
