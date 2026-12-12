from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


RobotStatus = Literal["online", "idle", "moving", "charging", "offline", "error"]
RobotType = Literal["AMR", "AGV"]
ROBOT_ID_PATTERN = r"^(AMR-(0[1-9]|1[0-2])|AGV-0[1-2])$"


class RobotTelemetryMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    robot_id: str = Field(pattern=ROBOT_ID_PATTERN)
    robot_type: RobotType | None = None
    status: RobotStatus | None = None
    battery_level: float | None = Field(
        default=None, ge=0, le=100, allow_inf_nan=False
    )
    current_location: str | None = Field(default=None, max_length=128)
    current_task: str | None = Field(default=None, max_length=128)
    timestamp: datetime | None = None

    @model_validator(mode="after")
    def require_telemetry_value(self) -> "RobotTelemetryMessage":
        if all(
            value is None
            for value in (
                self.robot_type,
                self.status,
                self.battery_level,
                self.current_location,
                self.current_task,
            )
        ):
            raise ValueError("Telemetry must include at least one robot field.")
        return self


class RobotStatusMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    robot_id: str = Field(pattern=ROBOT_ID_PATTERN)
    status: RobotStatus
    timestamp: datetime | None = None
