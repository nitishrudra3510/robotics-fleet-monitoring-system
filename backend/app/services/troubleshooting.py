from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.plc import PLCFault
from app.models.robot import Robot
from app.models.robot_log import RobotLog, TroubleshootingIncident
from app.schemas.robot_log import RobotLogResponse
from app.schemas.troubleshooting import TroubleshootingIncidentResponse
from app.services.robot_logs import add_robot_log, serialize_log


SCENARIO_CHECKS = {
    "amr07_obstruction": [
        "Inspect the recorded aisle location and verify physical clearance.",
        "Review the robot's navigation events and route-map constraints.",
        "Confirm a safe route is available before changing robot status.",
    ],
    "amr07_localization": [
        "Compare AMR-07's last known location with the latest navigation logs.",
        "Check localization confidence or position-estimate evidence available from the site.",
        "Do not force recovery until a safe position and route are confirmed.",
    ],
    "communication_loss": [
        "Check the selected robot's recent communication events and timestamps.",
        "Check the MQTT broker status separately from backend API health.",
        "Confirm fresh robot telemetry before treating communication as restored.",
    ],
    "low_battery": [
        "Compare the recorded battery level with the incident threshold.",
        "Review charging-station availability and the robot's assigned task.",
        "Confirm a fresh battery reading before recovering the incident.",
    ],
    "plc_sensor_fault": [
        "Review the PLC sensor fault history and current sensor state.",
        "Inspect the sensor and clear the simulated fault through the PLC API.",
        "Acknowledge the PLC reset latch; never restart the conveyor automatically.",
    ],
    "plc_motor_fault": [
        "Review the PLC fault history and conveyor interlock reasons.",
        "Inspect the simulated motor fault and clear it through the PLC API.",
        "Acknowledge the PLC reset latch; start the conveyor only by explicit command.",
    ],
}


def find_robot(session: Session, robot_code: str) -> Robot:
    robot = session.scalar(select(Robot).where(Robot.robot_code == robot_code))
    if robot is None:
        raise HTTPException(status_code=404, detail="Robot not found")
    return robot


def find_active_incident(
    session: Session, scenario_code: str, robot_id: str | None
) -> TroubleshootingIncident | None:
    statement = select(TroubleshootingIncident).where(
        TroubleshootingIncident.scenario_code == scenario_code,
        TroubleshootingIncident.status.in_(("active", "recovery_pending")),
    )
    if robot_id is None:
        statement = statement.where(TroubleshootingIncident.robot_id.is_(None))
    else:
        statement = statement.where(TroubleshootingIncident.robot_id == robot_id)
    return session.scalar(statement.order_by(TroubleshootingIncident.id.desc()))


def ensure_active_alert(
    session: Session,
    *,
    equipment_code: str,
    category: str,
    severity: str,
    message: str,
) -> None:
    active = session.scalar(
        select(Alert.id)
        .where(
            Alert.equipment_code == equipment_code,
            Alert.category == category,
            Alert.status == "open",
        )
        .limit(1)
    )
    if active is None:
        session.add(
            Alert(
                equipment_code=equipment_code,
                category=category,
                severity=severity,
                message=message,
                status="open",
            )
        )


def resolve_alert(session: Session, incident: TroubleshootingIncident) -> None:
    categories = {
        "amr07_obstruction": "troubleshooting:NAVIGATION_OBSTRUCTION",
        "amr07_localization": "troubleshooting:LOCALIZATION_LOST",
        "communication_loss": "troubleshooting:COMMUNICATION_LOSS",
        "low_battery": "troubleshooting:LOW_BATTERY",
    }
    category = categories.get(incident.scenario_code)
    if category is None:
        return
    alerts = session.scalars(
        select(Alert).where(
            Alert.equipment_code == (incident.robot_id or ""),
            Alert.category == category,
            Alert.status == "open",
        )
    ).all()
    now = datetime.now(timezone.utc)
    for alert in alerts:
        alert.status = "resolved"
        alert.resolved_at = now


def create_incident(
    session: Session,
    *,
    scenario_code: str,
    robot: Robot | None,
    message: str,
    event_code: str,
    severity: str,
    component: str,
    details: dict[str, Any],
    battery_threshold: float | None = None,
    plc_fault_code: str | None = None,
) -> TroubleshootingIncident:
    incident = TroubleshootingIncident(
        scenario_code=scenario_code,
        robot_id=robot.robot_code if robot is not None else None,
        status="active",
        location=robot.current_location if robot is not None else None,
        battery_threshold=battery_threshold,
        plc_fault_code=plc_fault_code,
        details=details,
    )
    session.add(incident)
    session.flush()
    add_robot_log(
        session,
        event_code=event_code,
        message=message,
        severity=severity,
        component=component,
        robot=robot,
        location=robot.current_location if robot is not None else None,
        event_metadata={"incident_id": incident.id, "scenario": scenario_code},
    )
    return incident


def serialize_incident(
    session: Session, incident: TroubleshootingIncident
) -> TroubleshootingIncidentResponse:
    robot = (
        session.scalar(select(Robot).where(Robot.robot_code == incident.robot_id))
        if incident.robot_id is not None
        else None
    )
    if incident.robot_id is None:
        logs = session.scalars(
            select(RobotLog)
            .where(RobotLog.component == "PLC")
            .order_by(RobotLog.timestamp.desc(), RobotLog.id.desc())
            .limit(5)
        ).all()
    else:
        logs = session.scalars(
            select(RobotLog)
            .where(RobotLog.robot_id == incident.robot_id)
            .order_by(RobotLog.timestamp.desc(), RobotLog.id.desc())
            .limit(5)
        ).all()
    alert_categories = {
        "amr07_obstruction": (
            incident.robot_id,
            "troubleshooting:NAVIGATION_OBSTRUCTION",
        ),
        "amr07_localization": (
            incident.robot_id,
            "troubleshooting:LOCALIZATION_LOST",
        ),
        "communication_loss": (
            incident.robot_id,
            "troubleshooting:COMMUNICATION_LOSS",
        ),
        "low_battery": (incident.robot_id, "troubleshooting:LOW_BATTERY"),
        "plc_sensor_fault": ("OMRON-PLC-01", "plc:SENSOR_FAULT"),
        "plc_motor_fault": ("OMRON-PLC-01", "plc:CONVEYOR_MOTOR_FAULT"),
    }
    equipment_code, alert_category = alert_categories[incident.scenario_code]
    alerts = session.scalars(
        select(Alert)
        .where(
            Alert.equipment_code == (equipment_code or ""),
            Alert.category == alert_category,
        )
        .order_by(Alert.id.desc())
        .limit(5)
    ).all()
    return TroubleshootingIncidentResponse(
        id=incident.id,
        scenario_code=incident.scenario_code,
        robot_id=incident.robot_id,
        status=incident.status,
        location=incident.location,
        battery_threshold=incident.battery_threshold,
        plc_fault_code=incident.plc_fault_code,
        details=incident.details,
        investigation_outcome=incident.investigation_outcome,
        started_at=incident.started_at,
        updated_at=incident.updated_at,
        resolved_at=incident.resolved_at,
        current_robot_status=robot.status if robot is not None else None,
        current_battery_level=robot.battery_level if robot is not None else None,
        latest_events=[serialize_log(log) for log in logs],
        related_alerts=[
            {
                "id": alert.id,
                "category": alert.category,
                "severity": alert.severity,
                "status": alert.status,
                "message": alert.message,
                "created_at": alert.created_at,
            }
            for alert in alerts
        ],
        suggested_checks=SCENARIO_CHECKS[incident.scenario_code],
    )
