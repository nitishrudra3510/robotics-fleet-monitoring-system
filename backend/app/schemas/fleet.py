from pydantic import BaseModel


class FleetSummaryResponse(BaseModel):
    total_robots: int
    amr_count: int
    agv_count: int
    online_count: int
    offline_count: int
    idle_count: int
    moving_count: int
    error_count: int
    average_battery_level: float


class FleetInitializationResponse(BaseModel):
    fleet_size: int
    inserted_count: int
    existing_count: int
    reset: bool


class SimulationStatusResponse(BaseModel):
    running: bool
    interval_seconds: float
