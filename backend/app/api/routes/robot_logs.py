from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.models.robot import Robot
from app.models.robot_log import RobotLog
from app.schemas.robot_log import (
    LogComponent,
    LogSeverity,
    RobotLogCreate,
    RobotLogPage,
    RobotLogResponse,
    RobotLogSummary,
)
from app.services.robot_logs import create_log_from_payload, serialize_log


router = APIRouter(prefix="/api/logs", tags=["logs"])
DatabaseSession = Annotated[Session, Depends(get_db)]


def _filters(
    *,
    robot_id: str | None,
    severity: str | None,
    component: str | None,
    event_code: str | None,
    search: str | None,
    start_time: datetime | None,
    end_time: datetime | None,
):
    conditions = []
    if robot_id is not None:
        conditions.append(RobotLog.robot_id == robot_id)
    if severity is not None:
        conditions.append(RobotLog.severity == severity)
    if component is not None:
        conditions.append(RobotLog.component == component)
    if event_code is not None:
        conditions.append(RobotLog.event_code == event_code)
    if search is not None:
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                RobotLog.event_code.ilike(pattern),
                RobotLog.message.ilike(pattern),
            )
        )
    if start_time is not None:
        conditions.append(RobotLog.timestamp >= start_time.astimezone(timezone.utc))
    if end_time is not None:
        conditions.append(RobotLog.timestamp <= end_time.astimezone(timezone.utc))
    return conditions


def _validate_time_range(
    start_time: datetime | None, end_time: datetime | None
) -> None:
    for label, value in (("start_time", start_time), ("end_time", end_time)):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise HTTPException(
                status_code=422,
                detail=f"{label} must include a timezone offset.",
            )
    if start_time is not None and end_time is not None:
        if start_time.astimezone(timezone.utc) > end_time.astimezone(timezone.utc):
            raise HTTPException(
                status_code=422,
                detail="start_time must be earlier than or equal to end_time.",
            )


@router.get(
    "",
    response_model=RobotLogPage,
    summary="Search operational robot and system logs",
)
def list_logs(
    session: DatabaseSession,
    robot_id: str | None = None,
    severity: LogSeverity | None = None,
    component: LogComponent | None = None,
    event_code: str | None = Query(default=None, pattern=r"^[A-Z][A-Z0-9_]{2,95}$"),
    search: str | None = Query(default=None, min_length=1, max_length=128),
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
) -> RobotLogPage:
    _validate_time_range(start_time, end_time)
    conditions = _filters(
        robot_id=robot_id,
        severity=severity,
        component=component,
        event_code=event_code,
        search=search,
        start_time=start_time,
        end_time=end_time,
    )
    total = session.scalar(
        select(func.count()).select_from(RobotLog).where(*conditions)
    ) or 0
    records = session.scalars(
        select(RobotLog)
        .where(*conditions)
        .order_by(RobotLog.timestamp.desc(), RobotLog.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return RobotLogPage(
        items=[serialize_log(record) for record in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/summary", response_model=RobotLogSummary, summary="Summarize logs")
def log_summary(session: DatabaseSession) -> RobotLogSummary:
    total = session.scalar(select(func.count()).select_from(RobotLog)) or 0
    severity_rows = session.execute(
        select(RobotLog.severity, func.count()).group_by(RobotLog.severity)
    ).all()
    component_rows = session.execute(
        select(RobotLog.component, func.count()).group_by(RobotLog.component)
    ).all()
    latest = session.scalar(
        select(RobotLog.timestamp).order_by(
            RobotLog.timestamp.desc(), RobotLog.id.desc()
        ).limit(1)
    )
    severities = {name: 0 for name in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")}
    severities.update({name: count for name, count in severity_rows})
    return RobotLogSummary(
        total=total,
        by_severity=severities,
        by_component={name: count for name, count in component_rows},
        latest_timestamp=latest,
    )


@router.get(
    "/robots/{robot_id}",
    response_model=RobotLogPage,
    summary="List logs for a robot",
)
def logs_for_robot(
    robot_id: str,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
) -> RobotLogPage:
    if session.scalar(select(Robot.id).where(Robot.robot_code == robot_id)) is None:
        raise HTTPException(status_code=404, detail="Robot not found")
    total = session.scalar(
        select(func.count()).select_from(RobotLog).where(RobotLog.robot_id == robot_id)
    ) or 0
    records = session.scalars(
        select(RobotLog)
        .where(RobotLog.robot_id == robot_id)
        .order_by(RobotLog.timestamp.desc(), RobotLog.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return RobotLogPage(
        items=[serialize_log(record) for record in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=RobotLogResponse,
    status_code=201,
    summary="Ingest a validated simulation or test log",
)
def create_log(payload: RobotLogCreate, session: DatabaseSession) -> RobotLogResponse:
    robot = None
    if payload.robot_id is not None:
        robot = session.scalar(
            select(Robot).where(Robot.robot_code == payload.robot_id)
        )
        if robot is None:
            raise HTTPException(status_code=404, detail="Robot not found")
        if payload.robot_type is not None and payload.robot_type != robot.robot_type:
            raise HTTPException(
                status_code=422,
                detail="robot_type does not match the referenced robot.",
            )
    record = create_log_from_payload(session, payload, robot)
    session.commit()
    session.refresh(record)
    return serialize_log(record)


@router.get(
    "/{log_id}",
    response_model=RobotLogResponse,
    responses={404: {"description": "Log entry not found"}},
    summary="Get a log entry",
)
def get_log(log_id: int, session: DatabaseSession) -> RobotLogResponse:
    record = session.get(RobotLog, log_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Log entry not found")
    return serialize_log(record)
