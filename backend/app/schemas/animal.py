from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AnimalStatus = Literal["active", "sold", "deceased", "transferred", "inactive"]
ProductionPurpose = Literal["fattening", "breeding_female", "breeding_male", "other"]
SortOrder = Literal["asc", "desc"]


def _clean_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class AnimalCreate(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str | None = Field(default=None, max_length=100)
    sex: str | None = Field(default=None, max_length=20)
    birth_date: date | None = None
    birth_date_is_estimated: bool = False
    origin: str | None = Field(default=None, max_length=150)
    production_purpose: ProductionPurpose
    status: AnimalStatus = "active"
    entry_date: date | None = None
    exit_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El identificador es obligatorio.")
        return cleaned

    @field_validator("name", "sex", "origin", "notes")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        return _clean_optional_text(value)

    @model_validator(mode="after")
    def validate_estimated_birth_date(self) -> AnimalCreate:
        if self.birth_date_is_estimated and self.birth_date is None:
            raise ValueError("Indica la fecha de nacimiento estimada.")
        return self


class AnimalUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, max_length=100)
    sex: str | None = Field(default=None, max_length=20)
    birth_date: date | None = None
    birth_date_is_estimated: bool | None = None
    origin: str | None = Field(default=None, max_length=150)
    production_purpose: ProductionPurpose | None = None
    status: AnimalStatus | None = None
    entry_date: date | None = None
    exit_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El identificador es obligatorio.")
        return cleaned

    @field_validator("name", "sex", "origin", "notes")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        return _clean_optional_text(value)


class AnimalStatusUpdate(BaseModel):
    status: AnimalStatus


class AnimalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str | None
    sex: str | None
    birth_date: date | None
    birth_date_is_estimated: bool
    age_days: int | None
    origin: str | None
    production_purpose: ProductionPurpose
    status: AnimalStatus
    entry_date: date | None
    exit_date: date | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class AnimalListResponse(BaseModel):
    items: list[AnimalResponse]
    total: int
    page: int
    page_size: int


class AnimalHistoryEntry(BaseModel):
    id: uuid.UUID
    action: str
    before_data: dict | None
    after_data: dict | None
    created_at: datetime
    username: str | None
