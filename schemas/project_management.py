
from datetime import datetime, timezone
from enum import Enum
import math

from pydantic import BaseModel, Field, field_validator, model_validator

from schemas.assignment import TaskAssignment
from schemas.milestones import Deliverable, Milestone
from schemas.monitoring import ProjectAlert
from schemas.project_plan import ProjectPlan


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"


class DelayRecord(BaseModel):
    task_id: int
    delay_hours: float = Field(gt=0)
    reason: str = Field(min_length=3)
    recorded_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class TaskProgress(BaseModel):
    task_id: int
    status: TaskStatus = TaskStatus.PENDING
    progress_percent: float = Field(default=0, ge=0, le=100)
    actual_hours_spent: float = Field(default=0, ge=0)

    # New task progress details
    completed_work: str = ""
    remaining_work: str = ""
    blockers: list[str] = Field(default_factory=list)
    comment: str = ""

    delays: list[DelayRecord] = Field(default_factory=list)
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("progress_percent", mode="before")
    @classmethod
    def validate_finite_progress(cls, value):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError("Progress percentage must be a finite number")
        return float(value)

    @field_validator("actual_hours_spent", mode="before")
    @classmethod
    def validate_finite_actual_hours(cls, value):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError("Actual hours spent must be a finite number")
        return float(value)

    @field_validator("blockers", mode="before")
    @classmethod
    def normalize_blockers(cls, value):
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("Blockers must be a list of strings")
        cleaned: list[str] = []
        for item in value:
            if not isinstance(item, str):
                raise ValueError("Each blocker entry must be a string")
            stripped = item.strip()
            if stripped:
                cleaned.append(stripped)
        return cleaned

    @model_validator(mode="after")
    def validate_completed_progress(self):
        if self.status == TaskStatus.COMPLETED:
            if self.progress_percent != 100:
                raise ValueError(
                    "Completed tasks must have 100% progress"
                )
        elif self.progress_percent == 100:
            raise ValueError(
                "Tasks with 100% progress must be completed"
            )
        elif self.status == TaskStatus.PENDING:
            if self.progress_percent != 0:
                raise ValueError(
                    "Pending tasks must have 0% progress"
                )
        elif self.status == TaskStatus.IN_PROGRESS:
            if not (0 < self.progress_percent < 100):
                raise ValueError(
                    "In progress tasks must have progress between 1% and 99%"
                )

        return self


class TaskActivity(BaseModel):
    """A permanent record of an individual task update."""

    task_id: int
    updated_by: str = "Unspecified"
    updater_role: str | None = None

    status: TaskStatus
    progress_percent: float = Field(ge=0, le=100)
    actual_hours_spent: float = Field(ge=0)

    completed_work: str = ""
    remaining_work: str = ""
    blockers: list[str] = Field(default_factory=list)
    comment: str = ""

    recorded_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("progress_percent", mode="before")
    @classmethod
    def validate_activity_progress(cls, value):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError("Progress percentage must be a finite number")
        return float(value)

    @field_validator("actual_hours_spent", mode="before")
    @classmethod
    def validate_activity_hours(cls, value):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError("Actual hours spent must be a finite number")
        return float(value)


class AssignmentChange(BaseModel):
    task_id: int
    previous_employee_id: str | None = None
    new_employee_id: str = Field(min_length=1)
    reason: str = Field(min_length=3)
    changed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class ProjectManagementState(BaseModel):
    plan: ProjectPlan
    task_progress: list[TaskProgress] = Field(min_length=1)
    assignments: list[TaskAssignment] = Field(default_factory=list)
    assignment_changes: list[AssignmentChange] = Field(
        default_factory=list
    )
    applied_delay_ids: list[str] = Field(default_factory=list)

    # New persistent task activity history
    activity_history: list[TaskActivity] = Field(default_factory=list)
    alerts: list[ProjectAlert] = Field(default_factory=list)
    milestones: list[Milestone] = Field(default_factory=list)
    deliverables: list[Deliverable] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_applied_delay_ids(self):
        if len(self.applied_delay_ids) != len(set(self.applied_delay_ids)):
            raise ValueError("Applied delay IDs must be unique")
        return self

    @model_validator(mode="after")
    def validate_task_records(self):
        plan_task_ids = {task.task_id for task in self.plan.tasks}

        progress_task_ids = [
            task.task_id for task in self.task_progress
        ]

        if len(progress_task_ids) != len(set(progress_task_ids)):
            raise ValueError("Task progress records must have unique IDs")

        if set(progress_task_ids) != plan_task_ids:
            raise ValueError(
                "Progress records must exist for every planned task "
                "and no other tasks"
            )

        assignment_pairs = [
            (assignment.task_id, assignment.employee_id)
            for assignment in self.assignments
        ]

        if len(assignment_pairs) != len(set(assignment_pairs)):
            raise ValueError(
                "An employee can only be assigned once to the same task"
            )

        for assignment in self.assignments:
            if assignment.task_id not in plan_task_ids:
                raise ValueError(
                    f"Assignment references unknown task {assignment.task_id}"
                )

        for delay in (
            delay
            for progress in self.task_progress
            for delay in progress.delays
        ):
            if delay.task_id not in plan_task_ids:
                raise ValueError(
                    f"Delay references unknown task {delay.task_id}"
                )

        for change in self.assignment_changes:
            if change.task_id not in plan_task_ids:
                raise ValueError(
                    f"Assignment change references unknown task "
                    f"{change.task_id}"
                )

        for activity in self.activity_history:
            if activity.task_id not in plan_task_ids:
                raise ValueError(
                    f"Activity references unknown task {activity.task_id}"
                )

        milestone_ids = [m.milestone_id for m in self.milestones]
        if len(milestone_ids) != len(set(milestone_ids)):
            raise ValueError("Milestone IDs must be unique")

        deliverable_ids = [d.deliverable_id for d in self.deliverables]
        if len(deliverable_ids) != len(set(deliverable_ids)):
            raise ValueError("Deliverable IDs must be unique")

        return self
