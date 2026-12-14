from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.engine import Engine


def test_database_tables_are_initialized(
    client: TestClient, database_engine: Engine
) -> None:
    assert set(inspect(database_engine).get_table_names()) >= {
        "robots",
        "alerts",
        "equipment",
    }


def test_create_retrieve_and_list_robot(client: TestClient) -> None:
    created = client.post(
        "/api/robots",
        json={
            "robot_code": "AMR-TEST-01",
            "robot_type": "AMR",
            "battery_level": 87.5,
            "current_location": "Aisle 2",
        },
    )

    assert created.status_code == 201
    robot = created.json()
    assert robot["robot_code"] == "AMR-TEST-01"
    assert robot["status"] == "online"

    retrieved = client.get(f"/api/robots/{robot['id']}")
    listed = client.get("/api/robots")

    assert retrieved.status_code == 200
    assert retrieved.json()["id"] == robot["id"]
    assert listed.status_code == 200
    assert [item["robot_code"] for item in listed.json()] == ["AMR-TEST-01"]


def test_update_robot(client: TestClient) -> None:
    created = client.post(
        "/api/robots",
        json={"robot_code": "AGV-TEST-01", "robot_type": "AGV"},
    )
    robot_id = created.json()["id"]

    updated = client.put(
        f"/api/robots/{robot_id}",
        json={
            "robot_code": "AGV-TEST-01",
            "robot_type": "AGV",
            "status": "charging",
            "battery_level": 42,
            "ip_address": "192.168.1.25",
            "current_location": "Charging station 1",
        },
    )

    assert updated.status_code == 200
    assert updated.json()["status"] == "charging"
    assert updated.json()["battery_level"] == 42


def test_delete_robot(client: TestClient) -> None:
    created = client.post(
        "/api/robots",
        json={"robot_code": "AMR-DELETE-01", "robot_type": "AMR"},
    )
    robot_id = created.json()["id"]

    deleted = client.delete(f"/api/robots/{robot_id}")

    assert deleted.status_code == 204
    assert deleted.content == b""
    assert client.get(f"/api/robots/{robot_id}").status_code == 404


def test_delete_robot_preserves_logs_and_clears_robot_reference(
    client: TestClient,
) -> None:
    created = client.post(
        "/api/robots",
        json={"robot_code": "AMR-LOG-DELETE", "robot_type": "AMR"},
    )
    robot_id = created.json()["id"]
    logged = client.post(
        "/api/logs",
        json={
            "robot_id": "AMR-LOG-DELETE",
            "severity": "INFO",
            "component": "task",
            "event_code": "ROBOT_DELETE_TEST",
            "message": "Log retained after robot deletion.",
        },
    )
    assert logged.status_code == 201

    deleted = client.delete(f"/api/robots/{robot_id}")

    assert deleted.status_code == 204
    log = client.get(f"/api/logs/{logged.json()['id']}").json()
    assert log["robot_id"] is None
    assert log["event_code"] == "ROBOT_DELETE_TEST"


def test_duplicate_robot_code_returns_conflict(client: TestClient) -> None:
    payload = {"robot_code": "AMR-DUP-01", "robot_type": "AMR"}
    assert client.post("/api/robots", json=payload).status_code == 201

    duplicate = client.post("/api/robots", json=payload)

    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]


def test_create_list_and_update_alert(client: TestClient) -> None:
    created = client.post(
        "/api/alerts",
        json={
            "equipment_code": "AMR-03",
            "severity": "high",
            "category": "battery",
            "message": "Battery level is below threshold",
        },
    )

    assert created.status_code == 201
    alert = created.json()
    assert alert["status"] == "open"
    assert alert["resolved_at"] is None
    assert client.get("/api/alerts").json()[0]["id"] == alert["id"]

    updated = client.put(
        f"/api/alerts/{alert['id']}", json={"status": "resolved"}
    )

    assert updated.status_code == 200
    assert updated.json()["status"] == "resolved"
    assert updated.json()["resolved_at"] is not None


def test_create_and_list_equipment(client: TestClient) -> None:
    created = client.post(
        "/api/equipment",
        json={
            "equipment_code": "CONV-01",
            "equipment_type": "conveyor",
            "location": "Transfer station A",
        },
    )

    assert created.status_code == 201
    equipment = created.json()
    assert equipment["equipment_code"] == "CONV-01"
    assert equipment["status"] == "online"

    listed = client.get("/api/equipment")

    assert listed.status_code == 200
    assert [item["equipment_code"] for item in listed.json()] == ["CONV-01"]


def test_missing_records_return_not_found(client: TestClient) -> None:
    assert client.get("/api/robots/999").status_code == 404
    assert client.put(
        "/api/robots/999",
        json={"robot_code": "AMR-MISSING", "robot_type": "AMR"},
    ).status_code == 404
    assert client.delete("/api/robots/999").status_code == 404
    assert client.put(
        "/api/alerts/999", json={"status": "resolved"}
    ).status_code == 404


def test_invalid_robot_input_returns_validation_error(client: TestClient) -> None:
    invalid_type = client.post(
        "/api/robots",
        json={"robot_code": "INVALID-01", "robot_type": "AGENT"},
    )
    invalid_battery = client.post(
        "/api/robots",
        json={
            "robot_code": "INVALID-02",
            "robot_type": "AMR",
            "battery_level": 101,
        },
    )
    missing_alert_message = client.post(
        "/api/alerts",
        json={
            "equipment_code": "AMR-01",
            "severity": "low",
            "category": "navigation",
        },
    )

    assert invalid_type.status_code == 422
    assert invalid_battery.status_code == 422
    assert missing_alert_message.status_code == 422
