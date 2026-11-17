from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ProductionPurpose = Literal["fattening", "breeding_female", "breeding_male", "other"]
RecordMode = Literal["group", "individual"]


# --- Programa y etapas ---


class FeedingProgramCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    effective_from: date
    effective_to: date | None = None


class FeedingProgramUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    effective_from: date | None = None
    effective_to: date | None = None


class FeedingStageCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    sort_order: int = Field(ge=0)
    start_age_day: int = Field(ge=0)
    end_age_day: int = Field(gt=0)
    daily_ration_kg_per_animal: Decimal = Field(ge=0)
    production_purpose: ProductionPurpose | None = None
    recipe_id: uuid.UUID | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def validate_age_range(self) -> FeedingStageCreate:
        # Rangos semiabiertos [inicio, fin): fin debe ser mayor que inicio.
        if self.end_age_day <= self.start_age_day:
            raise ValueError("end_age_day debe ser mayor que start_age_day (rango semiabierto).")
        return self


class FeedingStageUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    sort_order: int | None = Field(default=None, ge=0)
    start_age_day: int | None = Field(default=None, ge=0)
    end_age_day: int | None = Field(default=None, gt=0)
    daily_ration_kg_per_animal: Decimal | None = Field(default=None, ge=0)
    production_purpose: ProductionPurpose | None = None
    recipe_id: uuid.UUID | None = None
    is_active: bool | None = None


class FeedingStageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    program_id: uuid.UUID
    name: str
    sort_order: int
    start_age_day: int
    end_age_day: int
    daily_ration_kg_per_animal: Decimal
    ration_type: str
    production_purpose: ProductionPurpose | None = None
    recipe_id: uuid.UUID | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class FeedingProgramResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    effective_from: date
    effective_to: date | None = None
    is_active: bool
    stages: list[FeedingStageResponse] = []
    created_at: datetime
    updated_at: datetime


# --- Registro de alimentación ---


class FeedingRecordAnimalInput(BaseModel):
    animal_id: uuid.UUID
    # Obligatorias solo en modo individual; en modo grupal el servidor reparte.
    delivered_kg: Decimal | None = Field(default=None, ge=0)
    leftover_kg: Decimal | None = Field(default=None, ge=0)


class FeedingRecordCreate(BaseModel):
    feeding_date: date
    feed_product_id: uuid.UUID
    production_batch_id: uuid.UUID | None = None
    record_mode: RecordMode
    quantity_delivered_kg: Decimal | None = Field(default=None, ge=0)
    leftover_kg: Decimal | None = Field(default=None, ge=0)
    animals: list[FeedingRecordAnimalInput] = Field(min_length=1)
    notes: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def validate_group_quantities(self) -> FeedingRecordCreate:
        animal_ids = [item.animal_id for item in self.animals]
        if len(set(animal_ids)) != len(animal_ids):
            raise ValueError("Un mismo animal no puede repetirse en el registro.")
        if self.record_mode == "group":
            # El sobrante debe indicarse explícitamente aunque sea cero
            # (docs/06 §5): no se asume silenciosamente.
            if self.quantity_delivered_kg is None:
                raise ValueError("quantity_delivered_kg es obligatorio en modo grupal.")
            if self.leftover_kg is None:
                raise ValueError(
                    "leftover_kg es obligatorio en modo grupal (escribe 0 si no hubo sobrante)."
                )
            if self.leftover_kg > self.quantity_delivered_kg:
                raise ValueError("El sobrante no puede ser mayor que la cantidad entregada.")
        else:
            if self.quantity_delivered_kg is not None or self.leftover_kg is not None:
                raise ValueError(
                    "En modo individual las cantidades se indican por animal, no en el total."
                )
            for item in self.animals:
                if item.delivered_kg is None or item.leftover_kg is None:
                    raise ValueError(
                        "En modo individual cada animal debe indicar entregado y sobrante."
                    )
                if item.leftover_kg > item.delivered_kg:
                    raise ValueError("El sobrante de un animal no puede superar lo entregado.")
        return self


class FeedingRecordCorrectRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)
    record: FeedingRecordCreate


class FeedingRecordVoidRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class FeedingRecordAnimalResponse(BaseModel):
    animal_id: uuid.UUID
    animal_code: str
    delivered_share_kg: Decimal
    leftover_share_kg: Decimal
    consumed_share_kg: Decimal
    allocation_method: str
    stage_id: uuid.UUID | None = None
    stage_name: str | None = None
    recipe_version_id_snapshot: uuid.UUID | None = None
    cost_snapshot: Decimal | None = None


class FeedingRecordResponse(BaseModel):
    id: uuid.UUID
    feeding_date: date
    feed_product_id: uuid.UUID
    feed_product_name: str | None = None
    production_batch_id: uuid.UUID | None = None
    record_mode: RecordMode
    quantity_delivered_kg: Decimal
    leftover_kg: Decimal
    quantity_consumed_kg: Decimal
    unit_cost_per_kg_snapshot: Decimal | None = None
    status: Literal["posted", "voided"]
    voided_at: datetime | None = None
    voided_by: uuid.UUID | None = None
    void_reason: str | None = None
    corrects_record_id: uuid.UUID | None = None
    idempotency_key: str | None = None
    notes: str | None = None
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    animals: list[FeedingRecordAnimalResponse] = []


class FeedingRecordListResponse(BaseModel):
    page: int
    page_size: int
    total: int
    items: list[FeedingRecordResponse]
    from_date: date | None = None
    to_date: date | None = None


# --- Resumen de consumo (solo registros vigentes) ---


class FeedingSummaryAnimal(BaseModel):
    animal_id: uuid.UUID
    animal_code: str
    consumed_kg: Decimal
    cost_hnl: Decimal


class FeedingSummaryStage(BaseModel):
    stage_id: uuid.UUID | None = None
    stage_name: str | None = None
    consumed_kg: Decimal
    cost_hnl: Decimal


class FeedingSummaryResponse(BaseModel):
    from_date: date | None = None
    to_date: date | None = None
    group_total_kg: Decimal
    group_total_cost_hnl: Decimal
    by_animal: list[FeedingSummaryAnimal]
    by_stage: list[FeedingSummaryStage]


# --- Sugerencia de etapa por edad (solo lectura, valores planificados) ---


class FeedingSuggestionAnimal(BaseModel):
    animal_id: uuid.UUID
    animal_code: str
    age_days: int | None = None
    birth_date_is_estimated: bool = False
    stage_id: uuid.UUID | None = None
    stage_name: str | None = None
    planned_ration_kg_per_animal: Decimal | None = None
    stage_source: Literal["assignment", "age", "none"] = "none"


class FeedingSuggestionResponse(BaseModel):
    date: date
    animals: list[FeedingSuggestionAnimal]
