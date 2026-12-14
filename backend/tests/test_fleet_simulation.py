from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.main import create_app
from app.models.robot import Robot
from app.simulator.config import DEFAULT_FLEET
from app.simulator.service import simulate_tick


def test_fleet_initialization_creates_exact_composition(client: TestClient) -> None:
    initialized = client.post("/api/fleet/initialize")
    robots = client.get("/api/robots").json()
    by_code = {robot["robot_code"]: robot for robot in robots}

    assert initialized.status_code == 200
    assert initialized.json()["fleet_size"] == 14
    assert initialized.json()["inserted_count"] == 14
    assert len(robots) == 14
    assert sum(robot["robot_type"] == "AMR" for robot in robots) == 12
    assert sum(robot["robot_type"] == "AGV" for robot in robots) == 2
    assert {robot["robot_code"] for robot in robots} == {
        *(f"AMR-{number:02d}" for number in range(1, 13)),
        "AGV-01",
        "AGV-02",
    }
    assert by_code["AMR-07"]["current_location"] == "Aisle 3"
    assert by_code["AGV-01"]["current_location"] == "Transfer Station"
    assert by_code["AGV-02"]["current_location"] == "Transfer Station"
    assert by_code["AGV-01"]["current_task"] == "Waiting for PLC_READY"
    assert by_code["AGV-02"]["current_task"] == "Waiting for PLC_READY"


def test_reinitialization_preserves_records_and_reset_is_scoped(
    client: TestClient,
) -> None:
    client.post("/api/fleet/initialize")
    amr = client.get("/api/robots?robot_type=AMR").json()[0]
    client.put(
        f"/api/robots/{amr['id']}",
        json={
            "robot_code": amr["robot_code"],
            "robot_type": amr["robot_type"],
            "status": "error",
            "battery_level": 31,
            "current_location": "Aisle 4",
            "current_task": "Operator investigation",
        },
    )
    custom_robot = client.post(
        "/api/robots",
        json={
            "robot_code": "CUSTOM-01",
            "robot_type": "AMR",
            "status": "offline",
            "battery_level": 49,
        },
    ).json()

    repeated = client.post("/api/fleet/initialize")
    preserved = client.get(f"/api/robots/{amr['id']}").json()
    custom_before_reset = client.get(f"/api/robots/{custom_robot['id']}").json()

    assert repeated.json()["inserted_count"] == 0
    assert repeated.json()["existing_count"] == 14
    assert preserved["status"] == "error"
    assert preserved["battery_level"] == 31
    assert preserved["current_task"] == "Operator investigation"

    reset = client.post("/api/fleet/initialize?reset=true")
    reset_robot = client.get(f"/api/robots/{amr['id']}").json()
    custom_after_reset = client.get(f"/api/robots/{custom_robot['id']}").json()

    assert reset.status_code == 200
    assert reset.json()["reset"] is True
    assert reset_robot["status"] == "idle"
    assert reset_robot["battery_level"] == next(
        robot.battery_level for robot in DEFAULT_FLEET
        if robot.robot_code == amr["robot_code"]
    )
    assert custom_after_reset == custom_before_reset


def test_fleet_summary_reports_correct_counts(client: TestClient) -> None:
    client.post("/api/fleet/initialize")
    robots = client.get("/api/robots").json()
    by_code = {robot["robot_code"]: robot for robot in robots}
    for code, state in (
        ("AGV-01", "offline"),
        ("AGV-02", "moving"),
        ("AMR-01", "error"),
    ):
        robot = by_code[code]
        client.put(
            f"/api/robots/{robot['id']}",
            json={
                "robot_code": robot["robot_code"],
                "robot_type": robot["robot_type"],
                "status": state,
                "battery_level": robot["battery_level"],
                "current_location": robot["current_location"],
                "current_task": robot["current_task"],
            },
        )

    response = client.get("/api/fleet/summary")
    summary = response.json()

    assert response.status_code == 200
    assert summary["total_robots"] == 14
    assert summary["amr_count"] == 12
    assert summary["agv_count"] == 2
    assert summary["online_count"] == 13
    assert summary["offline_count"] == 1
    assert summary["idle_count"] == 11
    assert summary["moving_count"] == 1
    assert summary["error_count"] == 1
    assert summary["average_battery_level"] == round(
        sum(robot.battery_level for robot in DEFAULT_FLEET) / 14, 2
    )


def test_robot_type_and_status_filters(client: TestClient) -> None:
    client.post("/api/fleet/initialize")

    amrs = client.get("/api/robots?robot_type=AMR")
    agvs = client.get("/api/robots?robot_type=AGV")
    idle_robots = client.get("/api/robots?status=idle")
    invalid_type = client.get("/api/robots?robot_type=other")

    assert len(amrs.json()) == 12
    assert len(agvs.json()) == 2
    assert len(idle_robots.json()) == 14
    assert invalid_type.status_code == 422


def test_simulation_start_stop_and_status_are_idempotent(
    client: TestClient,
) -> None:
    initial = client.get("/api/simulation/status")
    started = client.post("/api/simulation/start")
    repeated_start = client.post("/api/simulation/start")
    running_status = client.get("/api/simulation/status")
    stopped = client.post("/api/simulation/stop")
    repeated_stop = client.post("/api/simulation/stop")
    stopped_status = client.get("/api/simulation/status")

    assert initial.json()["running"] is False
    assert started.status_code == 200
    assert started.json()["running"] is True
    assert repeated_start.json()["running"] is True
    assert running_status.json()["running"] is True
    assert stopped.json()["running"] is False
    assert repeated_stop.json()["running"] is False
    assert stopped_status.json()["running"] is False


def test_simulation_tick_assigns_and_completes_movement(
    client: TestClient, test_app: FastAPI
) -> None:
    client.post("/api/fleet/initialize")
    robot = next(
        item
        for item in client.get("/api/robots").json()
        if item["robot_code"] == "AMR-01"
    )
    original_location = robot["current_location"]
    original_battery = robot["battery_level"]
    session_factory = test_app.state.session_factory

    assert simulate_tick(session_factory) == 14
    assigned = client.get(f"/api/robots/{robot['id']}").json()
    assert assigned["status"] == "moving"
    assert assigned["current_task"].startswith("Move to: ")
    assert assigned["current_location"] == original_location

    simulate_tick(session_factory)
    completed = client.get(f"/api/robots/{robot['id']}").json()
    assert completed["status"] == "idle"
    assert completed["current_task"] is None
    assert completed["current_location"] != original_location
    assert completed["battery_level"] == original_battery - 2


def test_simulation_tick_handles_offline_error_and_charging_states(
    client: TestClient, test_app: FastAPI
) -> None:
    client.post("/api/fleet/initialize")
    with test_app.state.session_factory() as session:
        robots = {
            robot.robot_code: robot
            for robot in session.query(Robot).all()
        }
        robots["AMR-01"].status = "offline"
        robots["AMR-02"].status = "error"
        robots["AMR-03"].status = "charging"
        robots["AMR-03"].battery_level = 95
        robots["AMR-04"].battery_level = 8
        session.commit()

    simulate_tick(test_app.state.session_factory)
    robots = {robot["robot_code"]: robot for robot in client.get("/api/robots").json()}

    assert robots["AMR-01"]["status"] == "offline"
    assert robots["AMR-02"]["status"] == "error"
    assert robots["AMR-03"]["status"] == "idle"
    assert robots["AMR-03"]["battery_level"] == 100
    assert robots["AMR-04"]["status"] == "charging"
    assert robots["AMR-04"]["current_location"] == "Charging Station"


def test_startup_migration_adds_task_column_without_losing_existing_robot(
    database_engine: Engine,
) -> None:
    with database_engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE robots (
                    id INTEGER PRIMARY KEY,
                    robot_code VARCHAR(64) NOT NULL UNIQUE,
                    robot_type VARCHAR(3) NOT NULL,
                    status VARCHAR(32) NOT NULL,
                    battery_level FLOAT NOT NULL,
                    ip_address VARCHAR(45),
                    current_location VARCHAR(128),
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO robots (
                    robot_code, robot_type, status, battery_level,
                    current_location, created_at, updated_at
                ) VALUES (
                    'AMR-LEGACY', 'AMR', 'moving', 53,
                    'Aisle 2', '2026-01-01 00:00:00', '2026-01-01 00:00:00'
                )
                """
            )
        )

    application = create_app(
        database_engine=database_engine,
        simulation_interval_seconds=3600,
    )
    with TestClient(application) as client:
        robot = client.get("/api/robots/1")

    assert robot.status_code == 200
    assert robot.json()["robot_code"] == "AMR-LEGACY"
    assert robot.json()["status"] == "moving"
    assert robot.json()["current_task"] is None
