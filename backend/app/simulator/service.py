import asyncio
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.robot import Robot
from app.services.robot_logs import add_robot_log
from app.plc.service import TRANSFER_STATION_LOCATION, TransferOutcome
from app.simulator.config import WAITING_FOR_PLC_READY, WAREHOUSE_LOCATIONS

SessionFactory = Callable[[], Session]
TASK_PREFIX = "Move to: "
BATTERY_DRAIN_PER_MOVE = 2.0
BATTERY_CHARGE_PER_TICK = 10.0
LOW_BATTERY_THRESHOLD = 10.0


RobotStatePublisher = Callable[[dict[str, Any], str], None]
AGVTransferHandler = Callable[[Session, Robot], TransferOutcome | None]
TransferPublisher = Callable[[TransferOutcome], None]


def simulate_tick(
    session_factory: SessionFactory,
    state_publisher: RobotStatePublisher | None = None,
    transfer_handler: AGVTransferHandler | None = None,
    transfer_publisher: TransferPublisher | None = None,
) -> int:
    session = session_factory()
    published_states: list[tuple[dict[str, Any], str]] = []
    transfer_outcomes: list[TransferOutcome] = []
    try:
        robots = session.scalars(select(Robot).order_by(Robot.id)).all()
        now = datetime.now(timezone.utc)

        for robot in robots:
            previous_status = robot.status
            previous_battery = robot.battery_level
            waiting_for_plc_ready = (
                robot.robot_type == "AGV"
                and robot.current_location == TRANSFER_STATION_LOCATION
                and robot.current_task == WAITING_FOR_PLC_READY
            )
            robot.updated_at = now
            if robot.status in {"offline", "error"}:
                pass
            elif robot.status == "charging":
                robot.battery_level = min(
                    100.0, robot.battery_level + BATTERY_CHARGE_PER_TICK
                )
                if robot.battery_level >= 100.0:
                    robot.status = "idle"
                    if not waiting_for_plc_ready:
                        robot.current_task = None
            elif robot.battery_level <= LOW_BATTERY_THRESHOLD:
                robot.status = "charging"
                robot.current_location = "Charging Station"
                robot.current_task = None
            elif waiting_for_plc_ready:
                if transfer_handler is not None:
                    outcome = transfer_handler(session, robot)
                    if outcome is not None:
                        transfer_outcomes.append(outcome)
                        if outcome.accepted:
                            robot.battery_level = max(
                                0.0, robot.battery_level - BATTERY_DRAIN_PER_MOVE
                            )
                            robot.current_task = None
                        else:
                            robot.status = "error"
                            robot.current_task = (
                                f"Transfer rejected: {outcome.reason}"
                            )[:128]
            elif robot.status == "moving":
                destination = ""
                if robot.current_task and robot.current_task.startswith(TASK_PREFIX):
                    destination = robot.current_task[len(TASK_PREFIX) :]
                if destination not in WAREHOUSE_LOCATIONS:
                    destination = next_location(robot.current_location)
                if (
                    robot.robot_type == "AGV"
                    and destination == TRANSFER_STATION_LOCATION
                    and transfer_handler is not None
                ):
                    outcome = transfer_handler(session, robot)
                    if outcome is None:
                        robot.current_location = destination
                        robot.battery_level = max(
                            0.0, robot.battery_level - BATTERY_DRAIN_PER_MOVE
                        )
                        robot.status = "idle"
                        robot.current_task = WAITING_FOR_PLC_READY
                    elif outcome.accepted:
                        transfer_outcomes.append(outcome)
                        robot.current_location = destination
                        robot.battery_level = max(
                            0.0, robot.battery_level - BATTERY_DRAIN_PER_MOVE
                        )
                        robot.status = "idle"
                        robot.current_task = None
                    else:
                        transfer_outcomes.append(outcome)
                        robot.status = "error"
                        robot.current_task = (
                            f"Transfer rejected: {outcome.reason}"
                        )[:128]
                else:
                    robot.current_location = destination
                    robot.battery_level = max(
                        0.0, robot.battery_level - BATTERY_DRAIN_PER_MOVE
                    )
                    robot.status = "idle"
                    robot.current_task = None
            elif robot.status in {"idle", "online"}:
                destination = next_location(robot.current_location)
                robot.status = "moving"
                robot.current_task = f"{TASK_PREFIX}{destination}"

            updated_at = robot.updated_at
            if updated_at.tzinfo is None:
                updated_at = updated_at.replace(tzinfo=timezone.utc)
            if robot.status != previous_status:
                status_component = (
                    "task"
                    if robot.current_task
                    and robot.current_task.startswith("Transfer rejected:")
                    else "navigation"
                )
                add_robot_log(
                    session,
                    timestamp=now,
                    robot=robot,
                    event_code=f"ROBOT_STATUS_{robot.status.upper()}",
                    message=(
                        f"Robot status changed from {previous_status} to "
                        f"{robot.status}."
                    ),
                    severity="ERROR" if robot.status == "error" else "INFO",
                    component=status_component,
                    event_metadata={"previous_status": previous_status},
                )
            if (
                previous_battery > LOW_BATTERY_THRESHOLD
                and robot.battery_level <= LOW_BATTERY_THRESHOLD
            ):
                add_robot_log(
                    session,
                    timestamp=now,
                    robot=robot,
                    event_code="LOW_BATTERY_THRESHOLD_REACHED",
                    message=(
                        f"Battery reached the simulator threshold of "
                        f"{LOW_BATTERY_THRESHOLD:.1f}%."
                    ),
                    severity="WARNING",
                    component="battery",
                    event_metadata={"threshold": LOW_BATTERY_THRESHOLD},
                )
            published_states.append(
                (
                    {
                        "robot_id": robot.robot_code,
                        "robot_type": robot.robot_type,
                        "status": robot.status,
                        "battery_level": robot.battery_level,
                        "current_location": robot.current_location,
                        "current_task": robot.current_task,
                        "timestamp": updated_at.isoformat(),
                    },
                    previous_status,
                )
            )
        session.commit()
    finally:
        session.close()
    if state_publisher is not None:
        for state, previous_status in published_states:
            state_publisher(state, previous_status)
    if transfer_publisher is not None:
        for outcome in transfer_outcomes:
            transfer_publisher(outcome)
    return len(published_states)


def next_location(current_location: str | None) -> str:
    try:
        current_index = WAREHOUSE_LOCATIONS.index(current_location)
    except ValueError:
        current_index = -1
    return WAREHOUSE_LOCATIONS[(current_index + 1) % len(WAREHOUSE_LOCATIONS)]


class FleetSimulator:
    def __init__(
        self,
        session_factory: SessionFactory,
        interval_seconds: float,
        state_publisher: RobotStatePublisher | None = None,
        transfer_handler: AGVTransferHandler | None = None,
        transfer_publisher: TransferPublisher | None = None,
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError("Simulation interval must be greater than zero.")
        self._session_factory = session_factory
        self._interval_seconds = interval_seconds
        self._state_publisher = state_publisher
        self._transfer_handler = transfer_handler
        self._transfer_publisher = transfer_publisher
        self._task: asyncio.Task[None] | None = None
        self._lifecycle_lock = asyncio.Lock()
        self._stop_event = asyncio.Event()

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    @property
    def interval_seconds(self) -> float:
        return self._interval_seconds

    async def start(self) -> bool:
        async with self._lifecycle_lock:
            if self.is_running:
                return False
            if self._task is not None:
                self._task.result()
            self._stop_event = asyncio.Event()
            self._task = asyncio.create_task(self._run(), name="fleet-simulator")
            return True

    async def stop(self) -> bool:
        async with self._lifecycle_lock:
            task = self._task
            if task is None:
                return False
            self._stop_event.set()
            await task
            self._task = None
            return True

    async def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=self._interval_seconds
                )
            except TimeoutError:
                await asyncio.to_thread(
                    simulate_tick,
                    self._session_factory,
                    self._state_publisher,
                    self._transfer_handler,
                    self._transfer_publisher,
                )
