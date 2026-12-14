from dataclasses import dataclass
from typing import Literal


WAREHOUSE_LOCATIONS = (
    "Charging Station",
    "Aisle 1",
    "Aisle 2",
    "Aisle 3",
    "Aisle 4",
    "Transfer Station",
    "Conveyor Zone",
    "Loading Zone",
)
WAITING_FOR_PLC_READY = "Waiting for PLC_READY"


@dataclass(frozen=True)
class FleetRobotConfiguration:
    robot_code: str
    robot_type: Literal["AMR", "AGV"]
    battery_level: float
    current_location: str
    status: str = "idle"
    current_task: str | None = None


DEFAULT_FLEET = tuple(
    FleetRobotConfiguration(
        robot_code=f"AMR-{number:02d}",
        robot_type="AMR",
        battery_level=float(100 - (number * 7) % 31),
        current_location=(
            "Aisle 3"
            if number == 7
            else WAREHOUSE_LOCATIONS[
                (number - 1) % (len(WAREHOUSE_LOCATIONS) - 1) + 1
            ]
        ),
    )
    for number in range(1, 13)
) + (
    FleetRobotConfiguration(
        robot_code="AGV-01",
        robot_type="AGV",
        battery_level=88.0,
        current_location="Transfer Station",
        current_task=WAITING_FOR_PLC_READY,
    ),
    FleetRobotConfiguration(
        robot_code="AGV-02",
        robot_type="AGV",
        battery_level=76.0,
        current_location="Transfer Station",
        current_task=WAITING_FOR_PLC_READY,
    ),
)
