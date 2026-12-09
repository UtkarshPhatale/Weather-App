from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field, model_validator

MAX_RANGE_DAYS = 366


def _check_range(start: date | None, end: date | None) -> None:
    if start and end:
        if end < start:
            raise ValueError("end_date must be on or after start_date.")
        if (end - start).days + 1 > MAX_RANGE_DAYS:
            raise ValueError(f"Date range can span at most {MAX_RANGE_DAYS} days.")


class RecordCreate(BaseModel):
    location: str = Field(min_length=1, max_length=200)
    start_date: date
    end_date: date
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _valid_range(self):
        _check_range(self.start_date, self.end_date)
        return self


class RecordUpdate(BaseModel):
    """Editable fields. Changing location or dates re-fetches the temperatures."""

    location: str | None = Field(default=None, min_length=1, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _valid_range(self):
        _check_range(self.start_date, self.end_date)
        return self


class Record(BaseModel):
    id: int
    location: str
    latitude: float
    longitude: float
    start_date: date
    end_date: date
    avg_temp_c: float
    min_temp_c: float
    max_temp_c: float
    note: str | None = None
    created_at: str
    updated_at: str
