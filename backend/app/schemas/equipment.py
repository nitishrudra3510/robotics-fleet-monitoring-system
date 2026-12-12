from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EquipmentCreate(BaseModel):
    equipment_code: str = Field(min_length=1, max_length=64)
    equipment_type: str = Field(min_length=1, max_length=64)
    status: str = Field(default="online", min_length=1, max_length=32)
    location: str | None = Field(default=None, max_length=128)


class EquipmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    equipment_code: str
    equipment_type: str
    status: str
    location: str | None
    created_at: datetime
    updated_at: datetime
