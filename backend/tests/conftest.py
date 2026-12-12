from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

from app.database.session import create_database_engine
from app.main import create_app
from app.core.config import MQTTSettings


@pytest.fixture
def database_engine(tmp_path: Path) -> Iterator[Engine]:
    database_path = (tmp_path / "robotics_test.db").as_posix()
    engine = create_database_engine(f"sqlite:///{database_path}")
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def test_app(database_engine: Engine) -> FastAPI:
    return create_app(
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


@pytest.fixture
def client(test_app: FastAPI) -> Iterator[TestClient]:
    with TestClient(test_app) as test_client:
        yield test_client
