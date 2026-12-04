from datetime import date, datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class MilestoneStatus(str, Enum):
    UPCOMING = "upcoming"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class DeliverableStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    ACCEPTED = "accepted"


class Milestone(BaseModel):
    milestone_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str = ""
    target_week: int | None = Field(default=None, ge=1)
    target_date: date | None = None
    linked_task_ids: list[int] = Field(default_factory=list)
    status: MilestoneStatus = MilestoneStatus.UPCOMING
    completed_at: datetime | None = None
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Milestone title cannot be empty")
        return value.strip()

    @field_validator("linked_task_ids", mode="before")
    @classmethod
    def normalize_task_ids(cls, value):
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("linked_task_ids must be a list")
        seen: set[int] = set()
        result: list[int] = []
        for tid in value:
            if isinstance(tid, bool) or not isinstance(tid, int) or tid <= 0:
                raise ValueError(f"Invalid linked task ID: {tid!r}")
            if tid not in seen:
                seen.add(tid)
                result.append(tid)
        return result


class Deliverable(BaseModel):
    deliverable_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str = ""
    category: str = ""
    milestone_id: str | None = None
    linked_task_ids: list[int] = Field(default_factory=list)
    due_week: int | None = Field(default=None, ge=1)
    due_date: date | None = None
    status: DeliverableStatus = DeliverableStatus.PENDING
    submitted_at: datetime | None = None
    accepted_at: datetime | None = None
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Deliverable title cannot be empty")
        return value.strip()

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value):
        if value is None:
            return ""
        if not isinstance(value, str):
            raise ValueError("Deliverable category must be a string")
        return value.strip()

    @field_validator("linked_task_ids", mode="before")
    @classmethod
    def normalize_task_ids(cls, value):
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("linked_task_ids must be a list")
        seen: set[int] = set()
        result: list[int] = []
        for tid in value:
            if isinstance(tid, bool) or not isinstance(tid, int) or tid <= 0:
                raise ValueError(f"Invalid linked task ID: {tid!r}")
            if tid not in seen:
                seen.add(tid)
                result.append(tid)
        return result
