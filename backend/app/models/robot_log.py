from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class RobotLog(Base):
    __tablename__ = "robot_logs"
    __table_args__ = (
        Index("ix_robot_logs_timestamp_robot", "timestamp", "robot_id"),
        Index("ix_robot_logs_robot_severity", "robot_id", "severity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    robot_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("robots.robot_code", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    robot_type: Mapped[str | None] = mapped_column(String(3), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    component: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    event_code: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str | None] = mapped_column(String(128), nullable=True)
    event_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata", JSON, nullable=True
    )


class TroubleshootingIncident(Base):
    __tablename__ = "troubleshooting_incidents"
    __table_args__ = (
        Index(
            "ix_troubleshooting_incidents_status_started",
            "status",
            "started_at",
        ),
        Index(
            "ix_troubleshooting_incidents_robot_scenario",
            "robot_id",
            "scenario_code",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scenario_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    robot_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    location: Mapped[str | None] = mapped_column(String(128), nullable=True)
    battery_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    plc_fault_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    investigation_outcome: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
