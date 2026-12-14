from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.models.plc import PLCFault
from app.models.robot import Robot
from app.models.robot_log import TroubleshootingIncident
from app.schemas.troubleshooting import (
    CommunicationScenarioRequest,
    InvestigationOutcomeRequest,
    LowBatteryScenarioRequest,
    PLCFaultScenarioRequest,
    TroubleshootingIncidentResponse,
)
from app.services.robot_logs import add_robot_log
from app.services.troubleshooting import (
    create_incident,
    ensure_active_alert,
    find_active_incident,
    find_robot,
    resolve_alert,
    serialize_incident,
)


router = APIRouter(prefix="/api/troubleshooting", tags=["troubleshooting"])
DatabaseSession = Annotated[Session, Depends(get_db)]


def _activate(
    session: Session,
    *,
    scenario_code: str,
    robot: Robot | None,
    message: str,
    event_code: str,
    severity: str,
    component: str,
    details: dict,
    alert_category: str | None = None,
    alert_message: str | None = None,
    battery_threshold: float | None = None,
    plc_fault_code: str | None = None,
) -> TroubleshootingIncident:
    robot_id = robot.robot_code if robot is not None else None
    existing = find_active_incident(session, scenario_code, robot_id)
    if existing is not None:
        return existing
    incident = create_incident(
        session,
        scenario_code=scenario_code,
        robot=robot,
        message=message,
        event_code=event_code,
        severity=severity,
        component=component,
        details=details,
        battery_threshold=battery_threshold,
        plc_fault_code=plc_fault_code,
    )
    if alert_category is not None and robot is not None:
        ensure_active_alert(
            session,
            equipment_code=robot.robot_code,
            category=alert_category,
            severity=severity.lower(),
            message=alert_message or message,
        )
    return incident


@router.post(
    "/scenarios/amr07-obstruction/activate",
    response_model=TroubleshootingIncidentResponse,
    summary="Simulate AMR-07 stopped by an aisle obstruction",
)
def activate_amr07_obstruction(
    session: DatabaseSession,
) -> TroubleshootingIncidentResponse:
    robot = find_robot(session, "AMR-07")
    existing = find_active_incident(session, "amr07_obstruction", robot.robot_code)
    if existing is not None:
        return serialize_incident(session, existing)
    previous_status = robot.status
    robot.status = "error"
    robot.current_task = "Navigation obstruction: aisle clearance required"
    robot.updated_at = datetime.now(timezone.utc)
    incident = _activate(
        session,
        scenario_code="amr07_obstruction",
        robot=robot,
        message="Simulated navigation obstruction stopped AMR-07; location is the last reported position.",
        event_code="NAVIGATION_OBSTRUCTION_DETECTED",
        severity="ERROR",
        component="navigation",
        details={"previous_status": previous_status, "simulated": True},
        alert_category="troubleshooting:NAVIGATION_OBSTRUCTION",
        alert_message="AMR-07 stopped by a simulated navigation obstruction.",
    )
    session.commit()
    session.refresh(incident)
    return serialize_incident(session, incident)


@router.post(
    "/scenarios/amr07-localization/activate",
    response_model=TroubleshootingIncidentResponse,
    summary="Simulate AMR-07 localization uncertainty",
)
def activate_amr07_localization(
    session: DatabaseSession,
) -> TroubleshootingIncidentResponse:
    robot = find_robot(session, "AMR-07")
    existing = find_active_incident(
        session, "amr07_localization", robot.robot_code
    )
    if existing is not None:
        return serialize_incident(session, existing)
    previous_status = robot.status
    robot.status = "error"
    robot.current_task = "Localization lost: position uncertainty requires route review"
    robot.updated_at = datetime.now(timezone.utc)
    incident = _activate(
        session,
        scenario_code="amr07_localization",
        robot=robot,
        message=(
            "Simulated localization uncertainty stopped AMR-07; "
            "localization score 0.41 is below threshold 0.55 and "
            "38% of LiDAR beams are outside the map."
        ),
        event_code="AMR_LOCALIZATION_UNCERTAINTY",
        severity="ERROR",
        component="navigation",
        details={
            "previous_status": previous_status,
            "simulated": True,
            "localization_state": "uncertain",
            "localization_score": 0.41,
            "localization_threshold": 0.55,
            "lidar_beams_outside_map_percent": 38,
        },
        alert_category="troubleshooting:LOCALIZATION_LOST",
        alert_message="AMR-07 localization is uncertain in the simulated incident.",
    )
    session.commit()
    session.refresh(incident)
    return serialize_incident(session, incident)


@router.post(
    "/scenarios/communication-loss/activate",
    response_model=TroubleshootingIncidentResponse,
    summary="Simulate communication loss for one robot",
)
def activate_communication_loss(
    payload: CommunicationScenarioRequest,
    session: DatabaseSession,
) -> TroubleshootingIncidentResponse:
    robot = find_robot(session, payload.robot_id)
    rssi_dbm = payload.rssi_dbm
    keepalive_seconds = payload.keepalive_seconds
    rssi_note = (
        f" Weak Wi-Fi RSSI observed at {rssi_dbm:.1f} dBm."
        if rssi_dbm is not None
        else ""
    )
    keepalive_note = (
        f" MQTT keepalive configured for {keepalive_seconds} seconds."
        if keepalive_seconds is not None
        else ""
    )
    incident = _activate(
        session,
        scenario_code="communication_loss",
        robot=robot,
        message=(
            f"Simulated per-robot communication interruption for "
            f"{robot.robot_code}; backend and broker state are unchanged."
            f"{rssi_note}{keepalive_note}"
        ),
        event_code="ROBOT_COMMUNICATION_INTERRUPTED",
        severity="ERROR",
        component="communication",
        details={
            "simulation": "logical per-robot interruption",
            "mqtt_broker_state_changed": False,
            "backend_api_state_changed": False,
            "rssi_dbm": rssi_dbm,
            "keepalive_seconds": keepalive_seconds,
        },
        alert_category="troubleshooting:COMMUNICATION_LOSS",
        alert_message=f"Simulated communication interruption for {robot.robot_code}.",
    )
    session.commit()
    session.refresh(incident)
    return serialize_incident(session, incident)


@router.post(
    "/scenarios/low-battery/activate",
    response_model=TroubleshootingIncidentResponse,
    summary="Simulate a robot battery reading below a threshold",
)
def activate_low_battery(
    payload: LowBatteryScenarioRequest,
    session: DatabaseSession,
) -> TroubleshootingIncidentResponse:
    robot = find_robot(session, payload.robot_id)
    existing = find_active_incident(session, "low_battery", robot.robot_code)
    if existing is not None:
        return serialize_incident(session, existing)
    previous_level = robot.battery_level
    robot.battery_level = payload.battery_level
    robot.updated_at = datetime.now(timezone.utc)
    incident = _activate(
        session,
        scenario_code="low_battery",
        robot=robot,
        message=(
            f"Simulated battery reading {payload.battery_level:.1f}% is below "
            f"the configured {payload.threshold:.1f}% threshold."
        ),
        event_code="LOW_BATTERY_THRESHOLD_BREACHED",
        severity="WARNING",
        component="battery",
        details={
            "previous_battery_level": previous_level,
            "battery_level": payload.battery_level,
            "threshold": payload.threshold,
            "simulated": True,
        },
        alert_category="troubleshooting:LOW_BATTERY",
        alert_message=(
            f"{robot.robot_code} battery is below {payload.threshold:.1f}%."
        ),
        battery_threshold=payload.threshold,
    )
    session.commit()
    session.refresh(incident)
    return serialize_incident(session, incident)


@router.post(
    "/scenarios/plc-fault/activate",
    response_model=TroubleshootingIncidentResponse,
    summary="Activate a simulated PLC sensor or conveyor motor fault",
)
def activate_plc_fault(
    payload: PLCFaultScenarioRequest,
    session: DatabaseSession,
    request: Request,
) -> TroubleshootingIncidentResponse:
    scenario_code = (
        "plc_sensor_fault"
        if payload.fault_code == "SENSOR_FAULT"
        else "plc_motor_fault"
    )
    existing = find_active_incident(session, scenario_code, None)
    if existing is not None:
        return serialize_incident(session, existing)
    request.app.state.plc_service.set_fault(session, payload.fault_code, True)
    incident = _activate(
        session,
        scenario_code=scenario_code,
        robot=None,
        message=f"Simulated PLC fault {payload.fault_code} activated.",
        event_code="PLC_FAULT_ACTIVATED",
        severity="CRITICAL",
        component="PLC",
        details={"simulated": True},
        plc_fault_code=payload.fault_code,
    )
    session.commit()
    session.refresh(incident)
    return serialize_incident(session, incident)


@router.get(
    "/incidents",
    response_model=list[TroubleshootingIncidentResponse],
    summary="List troubleshooting incidents",
)
def list_incidents(
    session: DatabaseSession,
    status_filter: Annotated[
        str | None,
        Query(alias="status", pattern="^(active|recovery_pending|resolved)$"),
    ] = None,
    include_resolved: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[TroubleshootingIncidentResponse]:
    statement = select(TroubleshootingIncident)
    if status_filter is not None:
        statement = statement.where(TroubleshootingIncident.status == status_filter)
    elif not include_resolved:
        statement = statement.where(
            TroubleshootingIncident.status.in_(("active", "recovery_pending"))
        )
    incidents = session.scalars(
        statement.order_by(TroubleshootingIncident.started_at.desc()).limit(limit)
    ).all()
    return [serialize_incident(session, incident) for incident in incidents]


@router.post(
    "/incidents/{incident_id}/investigation",
    response_model=TroubleshootingIncidentResponse,
    summary="Record an investigation outcome without changing robot state",
)
def record_investigation(
    incident_id: int,
    payload: InvestigationOutcomeRequest,
    session: DatabaseSession,
) -> TroubleshootingIncidentResponse:
    incident = session.get(TroubleshootingIncident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    incident.investigation_outcome = payload.outcome.strip()
    incident.updated_at = datetime.now(timezone.utc)
    add_robot_log(
        session,
        event_code="INVESTIGATION_OUTCOME_RECORDED",
        message=f"Investigation outcome recorded for incident {incident.id}.",
        severity="INFO",
        component="task",
        robot_id=incident.robot_id,
        location=incident.location,
        event_metadata={"incident_id": incident.id},
    )
    session.commit()
    session.refresh(incident)
    return serialize_incident(session, incident)


@router.post(
    "/incidents/{incident_id}/recover",
    response_model=TroubleshootingIncidentResponse,
    summary="Record recovery after verifying current system state",
)
def recover_incident(
    incident_id: int,
    session: DatabaseSession,
    request: Request,
) -> TroubleshootingIncidentResponse:
    incident = session.get(TroubleshootingIncident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    if incident.status == "resolved":
        return serialize_incident(session, incident)

    robot = (
        session.scalar(select(Robot).where(Robot.robot_code == incident.robot_id))
        if incident.robot_id is not None
        else None
    )
    if incident.scenario_code == "amr07_obstruction":
        if robot is None or robot.status not in {"online", "idle", "moving"}:
            raise HTTPException(
                status_code=409,
                detail="AMR-07 must report a recovered status before resolving this incident.",
            )
        if robot.current_task and "obstruction" in robot.current_task.lower():
            raise HTTPException(
                status_code=409,
                detail="AMR-07 still reports the obstruction task.",
            )
    elif incident.scenario_code == "amr07_localization":
        if robot is None or robot.status not in {"online", "idle", "moving"}:
            raise HTTPException(
                status_code=409,
                detail="AMR-07 must report a recovered status before resolving localization.",
            )
        if robot.current_task and "localization" in robot.current_task.lower():
            raise HTTPException(
                status_code=409,
                detail="AMR-07 still reports a localization uncertainty task.",
            )
    elif incident.scenario_code == "low_battery":
        if (
            robot is None
            or incident.battery_threshold is None
            or robot.battery_level < incident.battery_threshold
        ):
            raise HTTPException(
                status_code=409,
                detail="A current battery reading at or above the incident threshold is required.",
            )
    elif incident.scenario_code in {"plc_sensor_fault", "plc_motor_fault"}:
        fault_code = incident.plc_fault_code
        active = session.scalar(
            select(PLCFault.id)
            .where(PLCFault.fault_code == fault_code, PLCFault.active.is_(True))
            .limit(1)
        ) is not None
        if active:
            request.app.state.plc_service.set_fault(session, fault_code, False)
            add_robot_log(
                session,
                event_code="PLC_FAULT_CLEARED",
                message=f"PLC fault {fault_code} cleared; verify and acknowledge the PLC reset latch.",
                severity="WARNING",
                component="PLC",
                event_metadata={"incident_id": incident.id, "fault_code": fault_code},
            )
        plc_status = request.app.state.plc_service.status(session)
        if plc_status["manual_reset_required"]:
            incident.status = "recovery_pending"
            incident.updated_at = datetime.now(timezone.utc)
            session.commit()
            session.refresh(incident)
            return serialize_incident(session, incident)

    incident.status = "resolved"
    incident.resolved_at = datetime.now(timezone.utc)
    incident.updated_at = incident.resolved_at
    resolve_alert(session, incident)
    add_robot_log(
        session,
        event_code="TROUBLESHOOTING_INCIDENT_RECOVERED",
        message=(
            f"Incident {incident.id} recovery was confirmed by its "
            "scenario-specific verification."
        ),
        severity="INFO",
        component="PLC" if incident.scenario_code.startswith("plc_") else "task",
        robot_id=incident.robot_id,
        location=robot.current_location if robot is not None else incident.location,
        event_metadata={"incident_id": incident.id, "scenario": incident.scenario_code},
    )
    session.commit()
    session.refresh(incident)
    return serialize_incident(session, incident)
