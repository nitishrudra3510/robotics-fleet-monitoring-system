import asyncio
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.engine import Engine

from app.api.routes.alerts import router as alerts_router
from app.api.routes.equipment import router as equipment_router
from app.api.routes.fleet import router as fleet_router
from app.api.routes.mqtt import router as mqtt_router
from app.api.routes.plc import router as plc_router
from app.api.routes.robot_logs import router as robot_logs_router
from app.api.routes.robots import router as robots_router
from app.api.routes.troubleshooting import router as troubleshooting_router
from app.database.base import Base
from app.database.migrations import migrate_robot_simulation_fields
from app.database.session import (
    create_database_engine,
    create_session_factory,
)
from app.core.config import SIMULATION_INTERVAL_SECONDS
from app.core.config import MQTTSettings, load_mqtt_settings
from app.models import (
    Alert,
    Equipment,
    PLCFault,
    PLCState,
    Robot,
    RobotLog,
    TransferEvent,
    TroubleshootingIncident,
)
from app.mqtt.service import MQTTService
from app.plc.service import PLCService
from app.simulator.service import FleetSimulator


def create_app(
    database_engine: Engine | None = None,
    database_url: str | None = None,
    simulation_interval_seconds: float | None = None,
    mqtt_settings: MQTTSettings | None = None,
) -> FastAPI:
    if database_engine is not None and database_url is not None:
        raise ValueError("Provide either database_engine or database_url, not both.")

    engine = database_engine or create_database_engine(database_url)
    session_factory = create_session_factory(engine)
    interval_seconds = (
        SIMULATION_INTERVAL_SECONDS
        if simulation_interval_seconds is None
        else simulation_interval_seconds
    )
    mqtt_service = MQTTService(
        mqtt_settings or load_mqtt_settings(),
        session_factory,
    )
    plc_service = PLCService(mqtt_service.publish_plc_event)
    simulator = FleetSimulator(
        session_factory,
        interval_seconds,
        state_publisher=mqtt_service.publish_robot_state,
        transfer_handler=plc_service.simulate_agv_arrival,
        transfer_publisher=plc_service.publish_simulated_transfer,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            Base.metadata.create_all(bind=engine)
            migrate_robot_simulation_fields(engine)
            plc_service.initialize(session_factory)
            await asyncio.to_thread(mqtt_service.start)
            yield
        finally:
            try:
                await simulator.stop()
            finally:
                try:
                    await asyncio.to_thread(mqtt_service.stop)
                finally:
                    engine.dispose()

    application = FastAPI(
        title="Robotics Fleet Monitoring & Support API",
        description="Backend API for the simulated robotics fleet monitoring system",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.db_engine = engine
    application.state.session_factory = session_factory
    application.state.simulator = simulator
    application.state.mqtt_service = mqtt_service
    application.state.plc_service = plc_service

    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(robots_router)
    application.include_router(alerts_router)
    application.include_router(equipment_router)
    application.include_router(fleet_router)
    application.include_router(mqtt_router)
    application.include_router(plc_router)
    application.include_router(robot_logs_router)
    application.include_router(troubleshooting_router)

    @application.get("/", tags=["health"])
    async def root() -> dict[str, str]:
        return {
            "name": "Robotics Fleet Monitoring & Support API",
            "status": "running",
        }

    @application.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "healthy"}

    return application


app = create_app()