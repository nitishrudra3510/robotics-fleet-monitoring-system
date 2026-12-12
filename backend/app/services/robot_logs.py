from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.robot import Robot
from app.models.robot_log import RobotLog
from app.schemas.robot_log import RobotLogCreate, RobotLogResponse


def add_robot_log(
    session: Session,
    *,
    event_code: str,
    message: str,
    severity: str,
    component: str,
    robot: Robot | None = None,
    robot_id: str | None = None,
    robot_type: str | None = None,
    location: str | None = None,
    event_metadata: dict[str, Any] | None = None,
    timestamp: datetime | None = None,
) -> RobotLog:
    record = RobotLog(
        timestamp=timestamp or datetime.now(timezone.utc),
        robot_id=robot.robot_code if robot is not None else robot_id,
        robot_type=robot.robot_type if robot is not None else robot_type,
        severity=severity,
        component=component,
        event_code=event_code,
        message=message,
        location=robot.current_location if robot is not None else location,
        event_metadata=event_metadata,
    )
    session.add(record)
    return record


def create_log_from_payload(
    session: Session, payload: RobotLogCreate, robot: Robot | None
) -> RobotLog:
    return add_robot_log(
        session,
        timestamp=payload.timestamp,
        robot=robot,
        robot_id=payload.robot_id,
        robot_type=robot.robot_type if robot is not None else payload.robot_type,
        severity=payload.severity,
        component=payload.component,
        event_code=payload.event_code,
        message=payload.message,
        location=payload.location or (robot.current_location if robot else None),
        event_metadata=payload.metadata,
    )


def serialize_log(record: RobotLog) -> RobotLogResponse:
    return RobotLogResponse(
        id=record.id,
        timestamp=record.timestamp,
        robot_id=record.robot_id,
        robot_type=record.robot_type,
        severity=record.severity,
        component=record.component,
        event_code=record.event_code,
        message=record.message,
        location=record.location,
        metadata=record.event_metadata,
    )
