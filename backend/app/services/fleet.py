from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.robot import Robot
from app.simulator.config import DEFAULT_FLEET


@dataclass(frozen=True)
class FleetSummary:
    total_robots: int
    amr_count: int
    agv_count: int
    online_count: int
    offline_count: int
    idle_count: int
    moving_count: int
    error_count: int
    average_battery_level: float


def initialize_fleet(session: Session, reset: bool = False) -> tuple[int, int]:
    fleet_codes = [robot.robot_code for robot in DEFAULT_FLEET]
    existing_robots = {
        robot.robot_code: robot
        for robot in session.scalars(
            select(Robot).where(Robot.robot_code.in_(fleet_codes))
        ).all()
    }

    inserted_count = 0
    for configuration in DEFAULT_FLEET:
        robot = existing_robots.get(configuration.robot_code)
        if robot is None:
            session.add(
                Robot(
                    robot_code=configuration.robot_code,
                    robot_type=configuration.robot_type,
                    status=configuration.status,
                    battery_level=configuration.battery_level,
                    current_location=configuration.current_location,
                    current_task=configuration.current_task,
                )
            )
            inserted_count += 1
        elif reset:
            robot.robot_type = configuration.robot_type
            robot.status = configuration.status
            robot.battery_level = configuration.battery_level
            robot.current_location = configuration.current_location
            robot.current_task = configuration.current_task

    session.commit()
    return inserted_count, len(existing_robots)


def get_fleet_summary(session: Session) -> FleetSummary:
    robots = list(session.scalars(select(Robot)).all())
    total = len(robots)
    return FleetSummary(
        total_robots=total,
        amr_count=sum(robot.robot_type == "AMR" for robot in robots),
        agv_count=sum(robot.robot_type == "AGV" for robot in robots),
        online_count=sum(robot.status != "offline" for robot in robots),
        offline_count=sum(robot.status == "offline" for robot in robots),
        idle_count=sum(robot.status == "idle" for robot in robots),
        moving_count=sum(robot.status == "moving" for robot in robots),
        error_count=sum(robot.status == "error" for robot in robots),
        average_battery_level=(
            round(sum(robot.battery_level for robot in robots) / total, 2)
            if total
            else 0.0
        ),
    )
