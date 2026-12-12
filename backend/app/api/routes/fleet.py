from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.schemas.fleet import (
    FleetInitializationResponse,
    FleetSummaryResponse,
    SimulationStatusResponse,
)
from app.services.fleet import get_fleet_summary, initialize_fleet
from app.simulator.config import DEFAULT_FLEET
from app.simulator.service import FleetSimulator


router = APIRouter(tags=["fleet", "simulation"])
DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get(
    "/api/fleet/summary",
    response_model=FleetSummaryResponse,
    summary="Get fleet summary",
    description="Summarize robot counts, operational states, and average battery.",
)
def fleet_summary(session: DatabaseSession) -> FleetSummaryResponse:
    return FleetSummaryResponse(**asdict(get_fleet_summary(session)))


@router.post(
    "/api/fleet/initialize",
    response_model=FleetInitializationResponse,
    summary="Initialize the default fleet",
    description=(
        "Insert any missing AMR-01–AMR-12 and AGV-01–AGV-02 records. "
        "Set reset=true to restore only those fleet robots to initial state."
    ),
)
def fleet_initialize(
    session: DatabaseSession,
    reset: Annotated[
        bool,
        Query(
            description=(
                "Restore the 14 configured fleet records without deleting "
                "unrelated robot records."
            )
        ),
    ] = False,
) -> FleetInitializationResponse:
    inserted_count, existing_count = initialize_fleet(session, reset=reset)
    return FleetInitializationResponse(
        fleet_size=len(DEFAULT_FLEET),
        inserted_count=inserted_count,
        existing_count=existing_count,
        reset=reset,
    )


@router.post(
    "/api/simulation/start",
    response_model=SimulationStatusResponse,
    summary="Start fleet simulation",
)
async def start_simulation(request: Request) -> SimulationStatusResponse:
    simulator: FleetSimulator = request.app.state.simulator
    await simulator.start()
    return SimulationStatusResponse(
        running=simulator.is_running,
        interval_seconds=simulator.interval_seconds,
    )


@router.post(
    "/api/simulation/stop",
    response_model=SimulationStatusResponse,
    summary="Stop fleet simulation",
)
async def stop_simulation(request: Request) -> SimulationStatusResponse:
    simulator: FleetSimulator = request.app.state.simulator
    await simulator.stop()
    return SimulationStatusResponse(
        running=simulator.is_running,
        interval_seconds=simulator.interval_seconds,
    )


@router.get(
    "/api/simulation/status",
    response_model=SimulationStatusResponse,
    summary="Get simulation status",
)
def simulation_status(request: Request) -> SimulationStatusResponse:
    simulator: FleetSimulator = request.app.state.simulator
    return SimulationStatusResponse(
        running=simulator.is_running,
        interval_seconds=simulator.interval_seconds,
    )
