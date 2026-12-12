from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import CheckConstraint, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Robot(Base):
    __tablename__ = "robots"
    __table_args__ = (
        CheckConstraint(
            "robot_type IN ('AMR', 'AGV')", name="ck_robots_robot_type"
        ),
        CheckConstraint(
            "battery_level >= 0 AND battery_level <= 100",
            name="ck_robots_battery_level",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    robot_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    robot_type: Mapped[Literal["AMR", "AGV"]] = mapped_column(
        String(3), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="online")
    battery_level: Mapped[float] = mapped_column(
        Float, nullable=False, default=100.0
    )
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    current_location: Mapped[str | None] = mapped_column(String(128), nullable=True)
    current_task: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
