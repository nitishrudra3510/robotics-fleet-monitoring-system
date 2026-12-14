from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.plc import PLCFault, PLCState, TransferEvent
from app.models.robot import Robot

PLC_CODE = "OMRON-PLC-01"
TRANSFER_STATION_CODE = "TRANSFER-01"
TRANSFER_STATION_LOCATION = "Transfer Station"

FAULTS: dict[str, tuple[str, str, bool]] = {
    "PLC_OFFLINE": ("PLC communication is offline.", "critical", True),
    "PLC_FAULT": ("PLC has an active simulated controller fault.", "critical", True),
    "CONVEYOR_MOTOR_FAULT": (
        "Conveyor motor fault is active.",
        "critical",
        True,
    ),
    "SENSOR_FAULT": ("Conveyor sensor fault is active.", "critical", True),
    "TRANSFER_STATION_UNAVAILABLE": (
        "Transfer station is unavailable.",
        "warning",
        False,
    ),
    "E_STOP_ACTIVE": (
        "Emergency stop is active; manual reset is required after release.",
        "critical",
        True,
    ),
}

MQTT_PLC_STATUS_TOPIC = "warehouse/plc/status"
MQTT_CONVEYOR_STATUS_TOPIC = "warehouse/conveyor/status"
MQTT_PLC_EVENTS_TOPIC = "warehouse/plc/events"
MQTT_TRANSFER_EVENTS_TOPIC = "warehouse/conveyor/transfers"

EventPublisher = Callable[[str, dict[str, Any]], bool]


class PLCConflict(Exception):
    pass


class PLCRecordNotFound(Exception):
    pass


@dataclass(frozen=True)
class TransferOutcome:
    transfer_id: int
    agv_code: str
    tote_code: str
    status: str
    reason: str | None
    created_at: datetime
    completed_at: datetime | None

    @property
    def accepted(self) -> bool:
        return self.status == "COMPLETED"

    def as_payload(self) -> dict[str, Any]:
        return {
            "event": "transfer_completed" if self.accepted else "transfer_rejected",
            "transfer_id": self.transfer_id,
            "agv_code": self.agv_code,
            "tote_code": self.tote_code,
            "station_code": TRANSFER_STATION_CODE,
            "status": self.status,
            "accepted": self.accepted,
            "reason": self.reason,
            "timestamp": (
                self.completed_at.isoformat()
                if self.completed_at is not None
                else self.created_at.isoformat()
            ),
        }


class PLCService:
    def __init__(self, event_publisher: EventPublisher | None = None) -> None:
        self._event_publisher = event_publisher

    def initialize(self, session_factory: Callable[[], Session]) -> None:
        with session_factory() as session:
            if session.get(PLCState, 1) is None:
                session.add(PLCState(id=1))
                session.commit()

    def status(self, session: Session) -> dict[str, Any]:
        state = self._get_state(session)
        return {
            "plc_code": PLC_CODE,
            "connected": state.is_connected,
            "plc_ready": self._plc_ready(state),
            "mode": state.mode,
            "health": state.health,
            "conveyor_motor_state": state.conveyor_motor_state,
            "conveyor_sensor_state": state.conveyor_sensor_state,
            "sensor_tote_present": state.sensor_tote_present,
            "emergency_stop_active": state.emergency_stop_active,
            "transfer_station_ready": state.transfer_station_ready,
            "manual_reset_required": state.manual_reset_required,
            "current_fault": state.current_fault,
            "updated_at": state.updated_at.isoformat(),
        }

    def conveyor_status(self, session: Session) -> dict[str, Any]:
        state = self._get_state(session)
        blockers = self._start_interlock_reasons(session, state)
        return {
            "motor_state": state.conveyor_motor_state,
            "sensor_state": state.conveyor_sensor_state,
            "sensor_tote_present": state.sensor_tote_present,
            "plc_ready": self._plc_ready(state),
            "transfer_station_ready": state.transfer_station_ready,
            "emergency_stop_active": state.emergency_stop_active,
            "can_start": not blockers,
            "interlock_reasons": blockers,
            "updated_at": state.updated_at.isoformat(),
        }

    def set_mode(self, session: Session, mode: str) -> dict[str, Any]:
        state = self._get_state(session)
        if not state.is_connected:
            raise PLCConflict("PLC is offline; operating mode cannot be changed.")
        if state.mode == mode:
            return self.status(session)
        state.mode = mode
        if mode != "AUTO":
            state.conveyor_motor_state = "STOPPED"
        self._touch(state)
        self._commit_and_publish(session, state, "operating_mode_changed")
        return self.status(session)

    def start_conveyor(self, session: Session) -> dict[str, Any]:
        state = self._get_state(session)
        blockers = self._start_interlock_reasons(session, state)
        if blockers:
            raise PLCConflict("Conveyor start interlock: " + "; ".join(blockers))
        if state.conveyor_motor_state == "RUNNING":
            return self.conveyor_status(session)
        state.conveyor_motor_state = "RUNNING"
        self._touch(state)
        self._commit_and_publish(session, state, "conveyor_started")
        return self.conveyor_status(session)

    def stop_conveyor(self, session: Session) -> dict[str, Any]:
        state = self._get_state(session)
        if state.conveyor_motor_state != "STOPPED":
            state.conveyor_motor_state = "STOPPED"
            self._touch(state)
            self._commit_and_publish(session, state, "conveyor_stopped")
        return self.conveyor_status(session)

    def set_emergency_stop(
        self, session: Session, active: bool
    ) -> dict[str, Any]:
        state = self._get_state(session)
        if state.emergency_stop_active == active:
            return self.status(session)
        state.emergency_stop_active = active
        if active:
            state.conveyor_motor_state = "STOPPED"
            state.manual_reset_required = True
            self._activate_fault(session, state, "E_STOP_ACTIVE")
            event_type = "emergency_stop_activated"
        else:
            state.manual_reset_required = True
            event_type = "emergency_stop_released_reset_required"
        self._refresh_state_health(session, state)
        self._touch(state)
        self._commit_and_publish(session, state, event_type)
        return self.status(session)

    def reset(self, session: Session) -> dict[str, Any]:
        state = self._get_state(session)
        if state.emergency_stop_active:
            raise PLCConflict(
                "Release the emergency stop before acknowledging the reset."
            )
        if not state.is_connected:
            raise PLCConflict("PLC is offline; reset is unavailable.")
        blocking_fault = session.scalar(
            select(PLCFault)
            .where(
                PLCFault.active.is_(True),
                PLCFault.severity == "critical",
                PLCFault.fault_code != "E_STOP_ACTIVE",
            )
            .order_by(PLCFault.id.desc())
        )
        if blocking_fault is not None:
            raise PLCConflict(
                f"Clear active fault {blocking_fault.fault_code} before reset."
            )
        if not state.sensor_healthy:
            raise PLCConflict("Repair the conveyor sensor before reset.")

        self._resolve_fault(session, "E_STOP_ACTIVE")
        state.manual_reset_required = False
        state.conveyor_motor_state = "STOPPED"
        self._refresh_state_health(session, state)
        self._update_current_fault(session, state)
        self._touch(state)
        self._commit_and_publish(session, state, "manual_reset_acknowledged")
        return self.status(session)

    def set_fault(
        self, session: Session, fault_code: str, active: bool
    ) -> dict[str, Any]:
        state = self._get_state(session)
        if fault_code not in FAULTS or fault_code == "E_STOP_ACTIVE":
            raise ValueError(f"Unsupported simulated PLC fault: {fault_code}")

        active_fault = session.scalar(
            select(PLCFault)
            .where(
                PLCFault.fault_code == fault_code,
                PLCFault.active.is_(True),
            )
            .order_by(PLCFault.id.desc())
        )
        changed = (active_fault is None) if active else (active_fault is not None)
        if not changed:
            return self.status(session)

        if active:
            self._apply_fault_condition(state, fault_code, True)
            _, _, critical = FAULTS[fault_code]
            if critical:
                state.manual_reset_required = True
                state.conveyor_motor_state = "STOPPED"
            self._activate_fault(session, state, fault_code)
            event_type = "fault_activated"
        else:
            self._apply_fault_condition(state, fault_code, False)
            self._resolve_fault(session, fault_code)
            event_type = "fault_condition_cleared_reset_required"

        self._refresh_state_health(session, state)
        self._update_current_fault(session, state)
        self._touch(state)
        self._commit_and_publish(
            session,
            state,
            event_type,
            {"fault_code": fault_code, "active": active},
        )
        return self.status(session)

    def faults(self, session: Session, active_only: bool = False) -> list[PLCFault]:
        statement = select(PLCFault)
        if active_only:
            statement = statement.where(PLCFault.active.is_(True))
        return list(session.scalars(statement.order_by(PLCFault.id.desc())).all())

    def transfers(
        self,
        session: Session,
        agv_code: str | None = None,
        limit: int = 100,
    ) -> list[TransferEvent]:
        statement = select(TransferEvent)
        if agv_code is not None:
            statement = statement.where(TransferEvent.agv_code == agv_code)
        return list(
            session.scalars(
                statement.order_by(TransferEvent.id.desc()).limit(limit)
            ).all()
        )

    def request_transfer(
        self,
        session: Session,
        agv_code: str,
        tote_code: str,
        *,
        arrived_at_station: bool = False,
        commit: bool = True,
    ) -> TransferOutcome:
        state = self._get_state(session)
        agv = session.scalar(select(Robot).where(Robot.robot_code == agv_code))
        if agv is None:
            raise PLCRecordNotFound(f"AGV {agv_code} was not found.")
        if agv.robot_type != "AGV":
            raise PLCConflict(f"Robot {agv_code} is not an AGV.")

        reason = self._transfer_rejection_reason(
            state, agv, arrived_at_station=arrived_at_station
        )
        now = datetime.now(timezone.utc)
        accepted = reason is None
        if accepted:
            state.sensor_tote_present = False
            state.updated_at = now
            agv.updated_at = now

        event = TransferEvent(
            agv_code=agv_code,
            tote_code=tote_code,
            station_code=TRANSFER_STATION_CODE,
            status="COMPLETED" if accepted else "REJECTED",
            reason=reason,
            created_at=now,
            completed_at=now,
        )
        session.add(event)
        session.flush()
        outcome = TransferOutcome(
            transfer_id=event.id,
            agv_code=agv_code,
            tote_code=tote_code,
            status=event.status,
            reason=reason,
            created_at=event.created_at,
            completed_at=event.completed_at,
        )
        if commit:
            self._touch(state)
            session.commit()
            self._publish(
                MQTT_TRANSFER_EVENTS_TOPIC,
                outcome.as_payload(),
            )
            self._publish_state(
                session,
                state,
                "transfer_completed" if accepted else "transfer_rejected",
            )
        return outcome

    def simulate_agv_arrival(
        self, session: Session, agv: Robot
    ) -> TransferOutcome | None:
        state = self._get_state(session)
        if not self._plc_ready(state):
            return None

        tote_code = (
            f"SIM-{agv.robot_code}-"
            f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
        )
        return self.request_transfer(
            session,
            agv.robot_code,
            tote_code,
            arrived_at_station=True,
            commit=False,
        )

    def publish_simulated_transfer(self, outcome: TransferOutcome) -> None:
        self._publish(MQTT_TRANSFER_EVENTS_TOPIC, outcome.as_payload())

    def _get_state(self, session: Session) -> PLCState:
        state = session.get(PLCState, 1)
        if state is None:
            state = PLCState(id=1)
            session.add(state)
            session.flush()
        return state

    @staticmethod
    def _plc_ready(state: PLCState) -> bool:
        return (
            state.conveyor_motor_state == "RUNNING"
            and not state.sensor_tote_present
            and not state.emergency_stop_active
        )

    def _start_interlock_reasons(
        self, session: Session, state: PLCState
    ) -> list[str]:
        reasons: list[str] = []
        if not state.is_connected:
            reasons.append("PLC is offline")
        if state.mode != "AUTO":
            reasons.append("PLC must be in AUTO mode")
        if state.health != "ONLINE":
            reasons.append(f"PLC health is {state.health}")
        if state.emergency_stop_active:
            reasons.append("emergency stop is active")
        if state.manual_reset_required:
            reasons.append("manual reset is required")
        if not state.sensor_healthy:
            reasons.append("conveyor sensor is faulted")
        if state.sensor_tote_present:
            reasons.append("conveyor sensor detects a tote")
        if not state.transfer_station_ready:
            reasons.append("transfer station is unavailable")
        active_critical = session.scalar(
            select(PLCFault.id)
            .where(
                PLCFault.active.is_(True),
                PLCFault.severity == "critical",
            )
            .limit(1)
        )
        if active_critical is not None and not any(
            "critical fault" in reason for reason in reasons
        ):
            reasons.append("an active critical fault must be cleared")
        return reasons

    @staticmethod
    def _transfer_rejection_reason(
        state: PLCState,
        agv: Robot,
        *,
        arrived_at_station: bool,
    ) -> str | None:
        if agv.status in {"offline", "error"}:
            return f"AGV {agv.robot_code} is {agv.status}."
        if not arrived_at_station and agv.current_location != TRANSFER_STATION_LOCATION:
            return "AGV must be at the Transfer Station."
        if not state.is_connected:
            return "PLC is offline."
        if state.health != "ONLINE":
            return f"PLC health is {state.health}."
        if state.mode != "AUTO":
            return "PLC must be in AUTO mode."
        if state.emergency_stop_active:
            return "Emergency stop is active."
        if state.manual_reset_required:
            return "Manual PLC reset is required."
        if not state.sensor_healthy:
            return "Conveyor sensor is faulted."
        if state.sensor_tote_present:
            return "Conveyor sensor is already occupied."
        if not state.transfer_station_ready:
            return "Transfer station is unavailable."
        if state.conveyor_motor_state != "RUNNING":
            return "Conveyor is stopped."
        return None

    def _activate_fault(
        self, session: Session, state: PLCState, fault_code: str
    ) -> None:
        message, severity, _ = FAULTS[fault_code]
        existing = session.scalar(
            select(PLCFault)
            .where(
                PLCFault.fault_code == fault_code,
                PLCFault.active.is_(True),
            )
            .order_by(PLCFault.id.desc())
        )
        if existing is None:
            session.add(
                PLCFault(
                    fault_code=fault_code,
                    message=message,
                    severity=severity,
                    active=True,
                )
            )

        category = f"plc:{fault_code}"
        active_alert = session.scalar(
            select(Alert)
            .where(
                Alert.equipment_code == PLC_CODE,
                Alert.category == category,
                Alert.status == "open",
            )
            .order_by(Alert.id.desc())
        )
        if active_alert is None:
            session.add(
                Alert(
                    equipment_code=PLC_CODE,
                    severity=severity,
                    category=category,
                    message=message,
                    status="open",
                )
            )
        state.current_fault = fault_code
        session.flush()

    def _resolve_fault(self, session: Session, fault_code: str) -> None:
        now = datetime.now(timezone.utc)
        active_faults = session.scalars(
            select(PLCFault).where(
                PLCFault.fault_code == fault_code,
                PLCFault.active.is_(True),
            )
        ).all()
        for fault in active_faults:
            fault.active = False
            fault.cleared_at = now

        category = f"plc:{fault_code}"
        alerts = session.scalars(
            select(Alert).where(
                Alert.equipment_code == PLC_CODE,
                Alert.category == category,
                Alert.status == "open",
            )
        ).all()
        for alert in alerts:
            alert.status = "resolved"
            alert.resolved_at = now
        session.flush()

    def _apply_fault_condition(
        self, state: PLCState, fault_code: str, active: bool
    ) -> None:
        if fault_code == "PLC_OFFLINE":
            state.is_connected = not active
        elif fault_code == "SENSOR_FAULT":
            state.sensor_healthy = not active
        elif fault_code == "TRANSFER_STATION_UNAVAILABLE":
            state.transfer_station_ready = not active
        elif active and fault_code in {
            "PLC_FAULT",
            "CONVEYOR_MOTOR_FAULT",
        }:
            state.conveyor_motor_state = "STOPPED"

    def _refresh_state_health(self, session: Session, state: PLCState) -> None:
        if not state.is_connected:
            state.health = "OFFLINE"
            state.conveyor_motor_state = "STOPPED"
            return
        critical_fault = session.scalar(
            select(PLCFault.id)
            .where(
                PLCFault.active.is_(True),
                PLCFault.severity == "critical",
            )
            .limit(1)
        )
        if critical_fault is not None:
            state.health = "FAULT"
            state.conveyor_motor_state = "STOPPED"
        else:
            state.health = "ONLINE"

    def _update_current_fault(self, session: Session, state: PLCState) -> None:
        active_fault = session.scalar(
            select(PLCFault)
            .where(PLCFault.active.is_(True))
            .order_by(PLCFault.id.desc())
        )
        if active_fault is not None:
            state.current_fault = active_fault.fault_code
        elif not state.manual_reset_required:
            state.current_fault = None

    def _commit_and_publish(
        self,
        session: Session,
        state: PLCState,
        event_type: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        session.commit()
        self._publish_state(session, state, event_type, extra)

    def _publish_state(
        self,
        session: Session,
        state: PLCState,
        event_type: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        status = self.status(session)
        conveyor = self.conveyor_status(session)
        timestamp = status["updated_at"]
        self._publish(MQTT_PLC_STATUS_TOPIC, status)
        self._publish(MQTT_CONVEYOR_STATUS_TOPIC, conveyor)
        event = {
            "event": event_type,
            "plc_code": PLC_CODE,
            "health": state.health,
            "mode": state.mode,
            "conveyor_motor_state": state.conveyor_motor_state,
            "timestamp": timestamp,
        }
        if extra:
            event.update(extra)
        self._publish(MQTT_PLC_EVENTS_TOPIC, event)

    def _publish(self, topic: str, payload: dict[str, Any]) -> None:
        if self._event_publisher is not None:
            self._event_publisher(topic, payload)

    @staticmethod
    def _touch(state: PLCState) -> None:
        state.updated_at = datetime.now(timezone.utc)
