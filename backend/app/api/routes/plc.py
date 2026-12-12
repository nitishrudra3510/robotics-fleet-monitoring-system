from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.models.plc import PLCFault
from app.plc.service import (
    PLCConflict,
    PLCRecordNotFound,
    PLCService,
    TransferOutcome,
)
from app.services.robot_logs import add_robot_log
from app.schemas.plc import (
    ConveyorStatusResponse,
    EmergencyStopRequest,
    PLCFaultInjectionRequest,
    PLCFaultResponse,
    PLCModeRequest,
    PLCStatusResponse,
    TransferRequest,
    TransferResponse,
)


router = APIRouter(prefix="/api/plc", tags=["plc", "conveyor"])
DatabaseSession = Annotated[Session, Depends(get_db)]


def _service(request: Request) -> PLCService:
    return request.app.state.plc_service


def _conflict(operation):
    try:
        return operation()
    except PLCConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


def _transfer_response(outcome: TransferOutcome) -> TransferResponse:
    return TransferResponse(
        id=outcome.transfer_id,
        agv_code=outcome.agv_code,
        tote_code=outcome.tote_code,
        station_code="TRANSFER-01",
        status=outcome.status,
        accepted=outcome.accepted,
        reason=outcome.reason,
        created_at=outcome.created_at,
        completed_at=outcome.completed_at,
    )


@router.get(
    "/status",
    response_model=PLCStatusResponse,
    summary="Get simulated PLC status",
    description="Read the persistent state of the software-simulated Omron PLC.",
)
def plc_status(session: DatabaseSession, request: Request) -> dict:
    return _service(request).status(session)


@router.get(
    "/conveyor",
    response_model=ConveyorStatusResponse,
    summary="Get conveyor and interlock status",
)
def conveyor_status(session: DatabaseSession, request: Request) -> dict:
    return _service(request).conveyor_status(session)


@router.post(
    "/mode",
    response_model=PLCStatusResponse,
    responses={409: {"description": "PLC is offline"}},
    summary="Set PLC operating mode",
)
def set_mode(
    payload: PLCModeRequest, session: DatabaseSession, request: Request
) -> dict:
    return _conflict(
        lambda: _service(request).set_mode(session, payload.mode)
    )


@router.post(
    "/conveyor/start",
    response_model=ConveyorStatusResponse,
    responses={409: {"description": "One or more conveyor interlocks are active"}},
    summary="Start the conveyor",
)
def start_conveyor(session: DatabaseSession, request: Request) -> dict:
    return _conflict(lambda: _service(request).start_conveyor(session))


@router.post(
    "/conveyor/stop",
    response_model=ConveyorStatusResponse,
    summary="Stop the conveyor",
)
def stop_conveyor(session: DatabaseSession, request: Request) -> dict:
    return _service(request).stop_conveyor(session)


@router.post(
    "/emergency-stop",
    response_model=PLCStatusResponse,
    summary="Activate or release the simulated emergency stop",
    description=(
        "An empty request activates the stop. Releasing it does not restart "
        "the conveyor; a manual reset and explicit start are still required."
    ),
)
def emergency_stop(
    session: DatabaseSession,
    request: Request,
    payload: Annotated[EmergencyStopRequest | None, Body()] = None,
) -> dict:
    active = True if payload is None else payload.active
    return _service(request).set_emergency_stop(session, active)


@router.post(
    "/reset",
    response_model=PLCStatusResponse,
    responses={409: {"description": "A safety condition prevents reset"}},
    summary="Acknowledge cleared PLC faults",
    description="Clears the manual-reset latch without restarting the conveyor.",
)
def reset_plc(session: DatabaseSession, request: Request) -> dict:
    return _conflict(lambda: _service(request).reset(session))


@router.get(
    "/faults",
    response_model=list[PLCFaultResponse],
    summary="List PLC fault history",
)
def list_faults(
    session: DatabaseSession,
    request: Request,
    active_only: bool = False,
) -> list:
    return _service(request).faults(session, active_only=active_only)


@router.post(
    "/faults",
    response_model=PLCStatusResponse,
    responses={422: {"description": "Unsupported simulated fault"}},
    summary="Inject or clear a simulated PLC fault",
    description=(
        "Development control for deterministic fault simulation. Clearing a "
        "critical fault does not clear the manual-reset latch."
    ),
)
def set_fault(
    payload: PLCFaultInjectionRequest,
    session: DatabaseSession,
    request: Request,
) -> dict:
    was_active = session.scalar(
        select(PLCFault.id)
        .where(
            PLCFault.fault_code == payload.fault_code,
            PLCFault.active.is_(True),
        )
        .limit(1)
    ) is not None
    result = _service(request).set_fault(session, payload.fault_code, payload.active)
    if was_active != payload.active:
        add_robot_log(
            session,
            event_code=(
                "PLC_FAULT_ACTIVATED" if payload.active else "PLC_FAULT_CLEARED"
            ),
            message=(
                f"PLC fault {payload.fault_code} "
                f"{'activated' if payload.active else 'cleared'}."
            ),
            severity=(
                "WARNING"
                if payload.fault_code == "TRANSFER_STATION_UNAVAILABLE"
                else "CRITICAL" if payload.active else "INFO"
            ),
            component="PLC",
            event_metadata={
                "fault_code": payload.fault_code,
                "active": payload.active,
            },
        )
        session.commit()
    return result


@router.get(
    "/transfers",
    response_model=list[TransferResponse],
    summary="List conveyor transfer history",
)
def list_transfers(
    session: DatabaseSession,
    request: Request,
    agv_code: Annotated[str | None, Query(pattern=r"^AGV-0[1-2]$")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[TransferResponse]:
    events = _service(request).transfers(session, agv_code=agv_code, limit=limit)
    return [
        TransferResponse(
            id=event.id,
            agv_code=event.agv_code,
            tote_code=event.tote_code,
            station_code=event.station_code,
            status=event.status,
            accepted=event.status == "COMPLETED",
            reason=event.reason,
            created_at=event.created_at,
            completed_at=event.completed_at,
        )
        for event in events
    ]


@router.post(
    "/transfers",
    response_model=TransferResponse,
    status_code=201,
    responses={
        404: {"description": "AGV was not found"},
        409: {"description": "Transfer was rejected by the PLC"},
    },
    summary="Request an AGV tote transfer",
)
def request_transfer(
    payload: TransferRequest,
    session: DatabaseSession,
    request: Request,
) -> TransferResponse:
    service = _service(request)
    try:
        outcome = service.request_transfer(
            session, payload.agv_code, payload.tote_code
        )
    except PLCRecordNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except PLCConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not outcome.accepted:
        raise HTTPException(
            status_code=409,
            detail=f"Transfer rejected: {outcome.reason}",
        )
    return _transfer_response(outcome)
