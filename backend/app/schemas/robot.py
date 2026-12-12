from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RobotCreate(BaseModel):
    robot_code: str = Field(min_length=1, max_length=64)
    robot_type: Literal["AMR", "AGV"]
    status: str = Field(default="online", min_length=1, max_length=32)
    battery_level: float = Field(default=100.0, ge=0, le=100)
    ip_address: str | None = Field(default=None, max_length=45)
    current_location: str | None = Field(default=None, max_length=128)
    current_task: str | None = Field(default=None, max_length=128)


class RobotUpdate(RobotCreate):
    pass


class RobotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    robot_code: str
    robot_type: Literal["AMR", "AGV"]
    status: str
    battery_level: float
    ip_address: str | None
    current_location: str | None
    current_task: str | None
    created_at: datetime
    updated_at: datetime
