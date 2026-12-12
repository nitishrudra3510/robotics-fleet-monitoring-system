from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AlertCreate(BaseModel):
    equipment_code: str = Field(min_length=1, max_length=64)
    severity: str = Field(min_length=1, max_length=24)
    category: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1)
    status: str = Field(default="open", min_length=1, max_length=32)


class AlertStatusUpdate(BaseModel):
    status: str = Field(min_length=1, max_length=32)


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    equipment_code: str
    severity: str
    category: str
    message: str
    status: str
    created_at: datetime
    resolved_at: datetime | None
