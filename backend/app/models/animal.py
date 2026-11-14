from __future__ import annotations

import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    String,
    Text,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.feeding import FeedingStage


class Animal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "animals"
    __table_args__ = (
        CheckConstraint(
            "production_purpose IN ('fattening', 'breeding_female', 'breeding_male', 'other')",
            name="ck_animals_production_purpose",
        ),
        CheckConstraint(
            "status IN ('active', 'sold', 'deceased', 'transferred', 'inactive')",
            name="ck_animals_status",
        ),
    )

    code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(100))
    sex: Mapped[str | None] = mapped_column(String(20))
    birth_date: Mapped[date | None] = mapped_column(Date, index=True)
    birth_date_is_estimated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    origin: Mapped[str | None] = mapped_column(String(150))
    production_purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", server_default=text("'active'"), index=True
    )
    entry_date: Mapped[date | None] = mapped_column(Date)
    exit_date: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)

    stage_assignments: Mapped[list[AnimalStageAssignment]] = relationship(back_populates="animal")


class AnimalStageAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "animal_stage_assignments"
    __table_args__ = (
        CheckConstraint(
            "source IN ('automatic', 'manual')", name="ck_animal_stage_assignments_source"
        ),
        Index("ix_animal_stage_assignments_animal_start", "animal_id", "started_on"),
    )

    animal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("animals.id"), index=True, nullable=False
    )
    stage_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("feeding_stages.id"), index=True, nullable=False
    )
    started_on: Mapped[date] = mapped_column(Date, nullable=False)
    ended_on: Mapped[date | None] = mapped_column(Date)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    animal: Mapped[Animal] = relationship(back_populates="stage_assignments")
    stage: Mapped[FeedingStage] = relationship("FeedingStage")
