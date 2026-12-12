import re
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


LogSeverity = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
LogComponent = Literal[
    "navigation",
    "battery",
    "communication",
    "motor",
    "sensor",
    "task",
    "PLC",
    "MQTT",
]

_SECRET_TEXT = re.compile(
    r"(?i)(?:\b(?:password|token|secret|authorization|api[_-]?key)\b\s*[:=]\s*\S+|"
    r"\bbearer\s+[A-Za-z0-9._~+/-]+=*)"
)
_SECRET_KEYS = {"password", "token", "secret", "authorization", "api_key", "apikey"}


def _contains_secret_key(value: Any) -> bool:
    if isinstance(value, dict):
        return any(
            str(key).lower() in _SECRET_KEYS or _contains_secret_key(item)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return any(_contains_secret_key(item) for item in value)
    if isinstance(value, str):
        return bool(_SECRET_TEXT.search(value))
    return False


class RobotLogCreate(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    robot_id: str | None = Field(default=None, min_length=1, max_length=64)
    robot_type: Literal["AMR", "AGV"] | None = None
    severity: LogSeverity
    component: LogComponent
    event_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,95}$")
    message: str = Field(min_length=1, max_length=2000)
    location: str | None = Field(default=None, max_length=128)
    metadata: dict[str, Any] | None = None

    @field_validator("timestamp")
    @classmethod
    def require_timezone_and_normalize_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include a timezone offset")
        return value.astimezone(timezone.utc)

    @field_validator("message")
    @classmethod
    def reject_secrets(cls, value: str) -> str:
        if _SECRET_TEXT.search(value):
            raise ValueError("message must not contain credentials or secrets")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message must contain non-whitespace text")
        return cleaned

    @field_validator("metadata")
    @classmethod
    def reject_secret_metadata(cls, value: dict[str, Any] | None):
        if value is not None and _contains_secret_key(value):
            raise ValueError("metadata must not contain credential or secret fields")
        return value


class RobotLogResponse(BaseModel):
    id: int
    timestamp: datetime
    robot_id: str | None
    robot_type: Literal["AMR", "AGV"] | None
    severity: LogSeverity
    component: LogComponent
    event_code: str
    message: str
    location: str | None
    metadata: dict[str, Any] | None

    @field_validator("timestamp", mode="before")
    @classmethod
    def normalize_database_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class RobotLogPage(BaseModel):
    items: list[RobotLogResponse]
    total: int
    limit: int
    offset: int


class RobotLogSummary(BaseModel):
    total: int
    by_severity: dict[str, int]
    by_component: dict[str, int]
    latest_timestamp: datetime | None

    @field_validator("latest_timestamp", mode="before")
    @classmethod
    def normalize_database_timestamp(cls, value: datetime | None):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            return value.replace(tzinfo=timezone.utc)
        return value
