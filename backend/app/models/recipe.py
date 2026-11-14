from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.ingredient import Ingredient


class Recipe(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "recipes"
    __table_args__ = (
        CheckConstraint("batch_basis_kg > 0", name="ck_recipes_batch_basis_kg"),
        CheckConstraint("target_batch_weight_kg > 0", name="ck_recipes_target_batch_weight_kg"),
    )

    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    stage_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("feeding_stages.id"), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    batch_basis_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    target_batch_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    versions: Mapped[list[RecipeVersion]] = relationship(
        back_populates="recipe", cascade="all, delete-orphan"
    )


class RecipeVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "recipe_versions"
    __table_args__ = (
        UniqueConstraint("recipe_id", "version_number", name="uq_recipe_versions_number"),
        CheckConstraint("version_number > 0", name="ck_recipe_versions_number"),
        CheckConstraint(
            "status IN ('draft', 'active', 'archived')", name="ck_recipe_versions_status"
        ),
    )

    recipe_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipes.id"), index=True, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="draft", server_default="draft", index=True
    )
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=False
    )

    recipe: Mapped[Recipe] = relationship(back_populates="versions")
    lines: Mapped[list[RecipeVersionLine]] = relationship(
        back_populates="version", cascade="all, delete-orphan"
    )


class RecipeVersionLine(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "recipe_version_lines"
    __table_args__ = (
        UniqueConstraint(
            "recipe_version_id", "ingredient_id", name="uq_recipe_version_lines_ingredient"
        ),
        CheckConstraint("quantity_kg > 0", name="ck_recipe_version_lines_quantity"),
    )

    recipe_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipe_versions.id"), index=True, nullable=False
    )
    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ingredients.id"), index=True, nullable=False
    )
    quantity_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    notes: Mapped[str | None] = mapped_column(Text)

    version: Mapped[RecipeVersion] = relationship(back_populates="lines")
    ingredient: Mapped[Ingredient] = relationship("Ingredient")
