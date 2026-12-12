from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.robot_log import RobotLogResponse


class RelatedAlertResponse(BaseModel):
    id: int
    category: str
    severity: str
    status: str
    message: str
    created_at: datetime

    @field_validator("created_at", mode="before")
    @classmethod
    def normalize_database_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class CommunicationScenarioRequest(BaseModel):
    robot_id: str = Field(min_length=1, max_length=64)
    rssi_dbm: float | None = Field(default=None, ge=-100, le=-30)
    keepalive_seconds: int | None = Field(default=None, ge=1, le=3600)


class LowBatteryScenarioRequest(CommunicationScenarioRequest):
    threshold: float = Field(default=20, gt=0, le=100)
    battery_level: float = Field(ge=0, le=100)

    @field_validator("battery_level")
    @classmethod
    def level_must_be_below_threshold(cls, value: float, info):
        threshold = info.data.get("threshold", 20)
        if value >= threshold:
            raise ValueError("battery_level must be below threshold")
        return value


class PLCFaultScenarioRequest(BaseModel):
    fault_code: Literal["SENSOR_FAULT", "CONVEYOR_MOTOR_FAULT"]


class InvestigationOutcomeRequest(BaseModel):
    outcome: str = Field(min_length=5, max_length=2000)


class TroubleshootingIncidentResponse(BaseModel):
    id: int
    scenario_code: str
    robot_id: str | None
    status: Literal["active", "recovery_pending", "resolved"]
    location: str | None
    battery_threshold: float | None
    plc_fault_code: str | None
    details: dict[str, Any]
    investigation_outcome: str | None
    started_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    current_robot_status: str | None
    current_battery_level: float | None
    latest_events: list[RobotLogResponse]
    related_alerts: list[RelatedAlertResponse]
    suggested_checks: list[str]

    @field_validator("started_at", "updated_at", "resolved_at", mode="before")
    @classmethod
    def normalize_database_timestamp(cls, value: datetime | None):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            return value.replace(tzinfo=timezone.utc)
        return value
