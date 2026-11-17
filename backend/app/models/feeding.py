from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class FeedingProgram(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "feeding_programs"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    stages: Mapped[list[FeedingStage]] = relationship(
        back_populates="program", order_by="FeedingStage.sort_order"
    )


class FeedingStage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "feeding_stages"
    __table_args__ = (
        CheckConstraint("start_age_day >= 0", name="ck_feeding_stages_start_age"),
        # Rangos semiabiertos [start_age_day, end_age_day) para evitar
        # solapamientos en los límites (docs/06 §2, supuesto D-001).
        CheckConstraint("end_age_day > start_age_day", name="ck_feeding_stages_age_range"),
        CheckConstraint("sort_order >= 0", name="ck_feeding_stages_sort_order"),
        CheckConstraint("daily_ration_kg_per_animal >= 0", name="ck_feeding_stages_daily_ration"),
        CheckConstraint(
            "ration_type = 'planned_per_animal_per_day'",
            name="ck_feeding_stages_ration_type",
        ),
        CheckConstraint(
            "production_purpose IS NULL OR production_purpose IN "
            "('fattening', 'breeding_female', 'breeding_male', 'other')",
            name="ck_feeding_stages_production_purpose",
        ),
    )

    program_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("feeding_programs.id"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    start_age_day: Mapped[int] = mapped_column(Integer, nullable=False)
    end_age_day: Mapped[int] = mapped_column(Integer, nullable=False)
    daily_ration_kg_per_animal: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    ration_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # NULL = aplica a todas las finalidades; permite rutas que se bifurcan
    # según el destino productivo del animal (supuesto D-018).
    production_purpose: Mapped[str | None] = mapped_column(String(32))
    recipe_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "recipes.id",
            name="fk_feeding_stages_recipe_id_recipes",
            use_alter=True,
        ),
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    program: Mapped[FeedingProgram] = relationship(back_populates="stages")
