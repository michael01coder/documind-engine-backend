from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

SnapshotStatus = Literal["PENDING", "PROCESSING", "COMPLETED", "FAILED"]


class SnapshotCreate(BaseModel):
    """A new snapshot starts in PENDING with zero counters."""


class SnapshotUpdate(BaseModel):
    status: SnapshotStatus | None = None
    file_count: int | None = Field(default=None, ge=0)
    symbol_count: int | None = Field(default=None, ge=0)
    error_message: str | None = None

    @model_validator(mode="after")
    def require_update_field(self):
        if not self.model_fields_set:
            raise ValueError("At least one snapshot field must be supplied")
        for field in ("status", "file_count", "symbol_count"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class SnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    version_number: int
    status: str
    file_count: int
    symbol_count: int
    error_message: str | None
    created_at: datetime
