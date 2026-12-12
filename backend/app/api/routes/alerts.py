from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.common import commit_or_raise_conflict
from app.database.dependencies import get_db
from app.models.alert import Alert
from app.schemas.alert import AlertCreate, AlertResponse, AlertStatusUpdate


router = APIRouter(prefix="/api/alerts", tags=["alerts"])
DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get(
    "",
    response_model=list[AlertResponse],
    summary="List alerts",
    description="Return all alerts ordered by their database ID.",
)
def list_alerts(session: DatabaseSession) -> list[Alert]:
    return list(session.scalars(select(Alert).order_by(Alert.id)).all())


@router.post(
    "",
    response_model=AlertResponse,
    status_code=201,
    summary="Create an alert",
)
def create_alert(payload: AlertCreate, session: DatabaseSession) -> Alert:
    alert = Alert(**payload.model_dump())
    session.add(alert)
    commit_or_raise_conflict(session)
    session.refresh(alert)
    return alert


@router.put(
    "/{alert_id}",
    response_model=AlertResponse,
    responses={404: {"description": "Alert not found"}},
    summary="Update alert status",
)
def update_alert_status(
    alert_id: int, payload: AlertStatusUpdate, session: DatabaseSession
) -> Alert:
    alert = session.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.status = payload.status
    alert.resolved_at = (
        datetime.now(timezone.utc) if payload.status == "resolved" else None
    )
    commit_or_raise_conflict(session)
    session.refresh(alert)
    return alert
