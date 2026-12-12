from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


PLCMode = Literal["AUTO", "MANUAL", "STOPPED"]
PLCHealth = Literal["ONLINE", "OFFLINE", "FAULT"]
ConveyorMotorState = Literal["RUNNING", "STOPPED"]
ConveyorSensorState = Literal["CLEAR", "BLOCKED", "FAULT"]
PLCFaultCode = Literal[
    "PLC_OFFLINE",
    "PLC_FAULT",
    "CONVEYOR_MOTOR_FAULT",
    "SENSOR_FAULT",
    "TRANSFER_STATION_UNAVAILABLE",
]


class PLCStatusResponse(BaseModel):
    plc_code: str
    connected: bool
    plc_ready: bool
    mode: PLCMode
    health: PLCHealth
    conveyor_motor_state: ConveyorMotorState
    conveyor_sensor_state: ConveyorSensorState
    sensor_tote_present: bool
    emergency_stop_active: bool
    transfer_station_ready: bool
    manual_reset_required: bool
    current_fault: str | None
    updated_at: datetime


class ConveyorStatusResponse(BaseModel):
    motor_state: ConveyorMotorState
    sensor_state: ConveyorSensorState
    sensor_tote_present: bool
    plc_ready: bool
    transfer_station_ready: bool
    emergency_stop_active: bool
    can_start: bool
    interlock_reasons: list[str]
    updated_at: datetime


class PLCModeRequest(BaseModel):
    mode: PLCMode


class EmergencyStopRequest(BaseModel):
    active: bool = True


class PLCFaultInjectionRequest(BaseModel):
    fault_code: PLCFaultCode
    active: bool = True


class PLCFaultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fault_code: str
    message: str
    severity: Literal["warning", "critical"]
    active: bool
    created_at: datetime
    cleared_at: datetime | None


class TransferRequest(BaseModel):
    agv_code: str = Field(pattern=r"^AGV-0[1-2]$")
    tote_code: str = Field(min_length=1, max_length=64)


class TransferResponse(BaseModel):
    id: int
    agv_code: str
    tote_code: str
    station_code: str
    status: Literal["COMPLETED", "REJECTED"]
    accepted: bool
    reason: str | None
    created_at: datetime
    completed_at: datetime | None
