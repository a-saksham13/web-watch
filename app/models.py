from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Monitor(Base):
    __tablename__ = "monitors"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    url: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    selector: Mapped[str] = mapped_column(
        String(500),
        nullable=False
    )

    data_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    operator: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    expected_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    interval_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(320),
        nullable=False
    )

    active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    last_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    last_condition_triggered: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    observations: Mapped[list["Observation"]] = relationship(
        back_populates="monitor",
        cascade="all, delete-orphan"
    )


class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    monitor_id: Mapped[int] = mapped_column(
        ForeignKey("monitors.id"),
        nullable=False,
        index=True
    )

    value: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    checked_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    success: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False
    )

    error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    monitor: Mapped["Monitor"] = relationship(
        back_populates="observations"
    )