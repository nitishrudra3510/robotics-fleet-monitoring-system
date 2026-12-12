from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class PLCState(Base):
    __tablename__ = "plc_states"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_plc_states_singleton"),
        CheckConstraint(
            "mode IN ('AUTO', 'MANUAL', 'STOPPED')",
            name="ck_plc_states_mode",
        ),
        CheckConstraint(
            "health IN ('ONLINE', 'OFFLINE', 'FAULT')",
            name="ck_plc_states_health",
        ),
        CheckConstraint(
            "conveyor_motor_state IN ('RUNNING', 'STOPPED')",
            name="ck_plc_states_motor_state",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    is_connected: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="AUTO")
    health: Mapped[str] = mapped_column(
        String(16), nullable=False, default="ONLINE"
    )
    conveyor_motor_state: Mapped[str] = mapped_column(
        String(16), nullable=False, default="STOPPED"
    )
    sensor_healthy: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    sensor_tote_present: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    emergency_stop_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    transfer_station_ready: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    manual_reset_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    current_fault: Mapped[str | None] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    @property
    def conveyor_sensor_state(self) -> str:
        if not self.sensor_healthy:
            return "FAULT"
        return "BLOCKED" if self.sensor_tote_present else "CLEAR"


class PLCFault(Base):
    __tablename__ = "plc_faults"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('warning', 'critical')",
            name="ck_plc_faults_severity",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    fault_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    cleared_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class TransferEvent(Base):
    __tablename__ = "plc_transfer_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agv_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    tote_code: Mapped[str] = mapped_column(String(64), nullable=False)
    station_code: Mapped[str] = mapped_column(
        String(64), nullable=False, default="TRANSFER-01"
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
