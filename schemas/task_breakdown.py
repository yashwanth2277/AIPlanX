
import math

from pydantic import BaseModel, Field, field_validator, model_validator


class Subtask(BaseModel):
    subtask_id: int
    title: str
    description: str
    estimated_hours: float = Field(gt=0)

    @field_validator("subtask_id", mode="before")
    @classmethod
    def validate_subtask_id(cls, value):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"Invalid subtask ID: {value!r} (must be a positive integer)")
        return value

    @field_validator("title", "description", mode="before")
    @classmethod
    def validate_non_empty_text(cls, value, info):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Subtask {info.field_name} cannot be empty")
        return value.strip()

    @field_validator("estimated_hours", mode="before")
    @classmethod
    def validate_finite_hours(cls, value):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(
                f"Subtask has invalid estimated hours: {value!r} (must be a finite positive number)"
            )
        return float(value)


class TaskBreakdown(BaseModel):
    task_id: int
    task_title: str
    parent_estimated_hours: float = Field(gt=0)
    subtasks: list[Subtask] = Field(min_length=1)

    @field_validator("task_id", mode="before")
    @classmethod
    def validate_task_id(cls, value):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"Invalid breakdown task_id: {value!r}")
        return value

    @field_validator("task_title", mode="before")
    @classmethod
    def validate_task_title(cls, value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Breakdown task_title cannot be empty")
        return value.strip()

    @field_validator("parent_estimated_hours", mode="before")
    @classmethod
    def validate_parent_hours(cls, value):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(
                f"Invalid parent_estimated_hours: {value!r} (must be a finite positive number)"
            )
        return float(value)

    @model_validator(mode="after")
    def validate_unique_subtask_ids(self):
        seen: set[int] = set()
        for subtask in self.subtasks:
            if subtask.subtask_id in seen:
                raise ValueError(
                    f"Task T{self.task_id} contains duplicate subtask ID: {subtask.subtask_id}"
                )
            seen.add(subtask.subtask_id)
        return self

    @model_validator(mode="after")
    def validate_subtask_hours(self):
        total = sum(subtask.estimated_hours for subtask in self.subtasks)

        if abs(total - self.parent_estimated_hours) > 0.1:
            raise ValueError(
                f"Subtask hours total ({total}) must match "
                f"parent task hours ({self.parent_estimated_hours})"
            )

        return self
