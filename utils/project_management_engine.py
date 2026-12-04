
from datetime import datetime, timezone
import math

from schemas.project_management import (
    DelayRecord,
    ProjectManagementState,
    TaskActivity,
    TaskProgress,
    TaskStatus,
)
from schemas.project_plan import ProjectPlan
from utils.milestone_engine import sync_milestones_with_progress


def calculate_project_progress(
    plan: ProjectPlan,
    task_progress: list[TaskProgress],
) -> float:
    """Calculate hour-weighted project completion percentage (0.0 to 100.0).

    Project Progress (%) = sum(task.estimated_hours * task_progress_percent)
                           / sum(all task estimated_hours)
    Safely returns 0.0 when total estimated effort is zero or invalid.
    """
    progress_by_id = {record.task_id: record for record in task_progress}
    total_estimated = 0.0
    weighted_progress = 0.0

    for task in plan.tasks:
        hours = task.estimated_hours
        if (
            isinstance(hours, bool)
            or not isinstance(hours, (int, float))
            or not math.isfinite(hours)
            or hours <= 0
        ):
            continue

        total_estimated += float(hours)
        record = progress_by_id.get(task.task_id)
        if record is not None:
            pct = record.progress_percent
            if (
                not isinstance(pct, bool)
                and isinstance(pct, (int, float))
                and math.isfinite(pct)
            ):
                clamped_pct = max(0.0, min(100.0, float(pct)))
                weighted_progress += float(hours) * clamped_pct

    if total_estimated <= 0 or not math.isfinite(total_estimated):
        return 0.0

    return round(max(0.0, min(100.0, weighted_progress / total_estimated)), 1)


def update_task_progress(
    state: ProjectManagementState,
    task_id: int,
    status: TaskStatus,
    progress_percent: float,
    actual_hours_spent: float | None = None,
    completed_work: str | None = None,
    remaining_work: str | None = None,
    blockers: list[str] | None = None,
    comment: str | None = None,
    updated_by: str = "Unspecified",
    updater_role: str | None = None,
) -> ProjectManagementState:
    """Update task progress and preserve a permanent activity history."""

    plan_tasks = {
        task.task_id: task
        for task in state.plan.tasks
    }

    progress_records = {
        record.task_id: record
        for record in state.task_progress
    }

    if task_id not in plan_tasks:
        raise ValueError(f"Unknown task ID: {task_id}")

    current = progress_records[task_id]

    if current.status == TaskStatus.COMPLETED:
        raise ValueError("Completed tasks cannot be updated")

    if (
        isinstance(progress_percent, bool)
        or not isinstance(progress_percent, (int, float))
        or not math.isfinite(progress_percent)
        or progress_percent < 0
        or progress_percent > 100
    ):
        raise ValueError("Progress percentage must be a finite number between 0 and 100")

    if actual_hours_spent is not None:
        if (
            isinstance(actual_hours_spent, bool)
            or not isinstance(actual_hours_spent, (int, float))
            or not math.isfinite(actual_hours_spent)
            or actual_hours_spent < 0
        ):
            raise ValueError("Actual hours cannot be negative, NaN, or infinite")

    if status == TaskStatus.PENDING and progress_percent != 0:
        raise ValueError("Pending tasks must have 0% progress")

    if status == TaskStatus.IN_PROGRESS and not (0 < progress_percent < 100):
        raise ValueError("In progress tasks must have progress between 1% and 99%")

    if status == TaskStatus.BLOCKED and progress_percent == 100:
        raise ValueError("Tasks with 100% progress must be completed")

    if status == TaskStatus.COMPLETED:
        if progress_percent != 100:
            raise ValueError("Completed tasks require 100% progress")

        for dependency_id in plan_tasks[task_id].dependencies:
            dependency = progress_records[dependency_id]

            if dependency.status != TaskStatus.COMPLETED:
                raise ValueError(
                    f"Cannot complete task {task_id}: "
                    f"dependency {dependency_id} is not completed"
                )

    updated_at = datetime.now(timezone.utc)

    new_hours = (
        float(actual_hours_spent)
        if actual_hours_spent is not None
        else current.actual_hours_spent
    )

    if blockers is not None:
        new_blockers = [
            item.strip()
            for item in blockers
            if isinstance(item, str) and item.strip()
        ]
    else:
        new_blockers = current.blockers

    new_completed_work = (
        completed_work.strip()
        if completed_work is not None
        else current.completed_work
    )

    new_remaining_work = (
        remaining_work.strip()
        if remaining_work is not None
        else current.remaining_work
    )

    new_comment = (
        comment.strip()
        if comment is not None
        else current.comment
    )

    updated_record = TaskProgress(
        task_id=current.task_id,
        status=status,
        progress_percent=progress_percent,
        actual_hours_spent=new_hours,
        completed_work=new_completed_work,
        remaining_work=new_remaining_work,
        blockers=new_blockers,
        comment=new_comment,
        delays=current.delays,
        updated_at=updated_at,
    )

    activity = TaskActivity(
        task_id=task_id,
        updated_by=updated_by,
        updater_role=updater_role,
        status=status,
        progress_percent=progress_percent,
        actual_hours_spent=new_hours,
        completed_work=new_completed_work,
        remaining_work=new_remaining_work,
        blockers=new_blockers,
        comment=new_comment,
        recorded_at=updated_at,
    )

    updated_records = [
        updated_record if record.task_id == task_id else record
        for record in state.task_progress
    ]
    synced_milestones = sync_milestones_with_progress(
        state.milestones,
        updated_records,
        now=updated_at,
    )

    return ProjectManagementState(
        plan=state.plan,
        task_progress=updated_records,
        assignments=state.assignments,
        assignment_changes=state.assignment_changes,
        applied_delay_ids=state.applied_delay_ids,
        activity_history=[
            *state.activity_history,
            activity,
        ],
        alerts=state.alerts,
        milestones=synced_milestones,
        deliverables=state.deliverables,
    )


def record_task_delay(
    state: ProjectManagementState,
    task_id: int,
    delay_hours: float,
    reason: str,
) -> ProjectManagementState:
    """Record a delay without modifying the original state."""

    progress_records = {
        record.task_id: record
        for record in state.task_progress
    }

    if task_id not in progress_records:
        raise ValueError(f"Unknown task ID: {task_id}")

    current = progress_records[task_id]

    delay = DelayRecord(
        task_id=task_id,
        delay_hours=delay_hours,
        reason=reason,
    )

    updated_record = TaskProgress(
        task_id=current.task_id,
        status=current.status,
        progress_percent=current.progress_percent,
        actual_hours_spent=current.actual_hours_spent,
        completed_work=current.completed_work,
        remaining_work=current.remaining_work,
        blockers=current.blockers,
        comment=current.comment,
        delays=[*current.delays, delay],
        updated_at=datetime.now(timezone.utc),
    )

    updated_records = [
        updated_record if record.task_id == task_id else record
        for record in state.task_progress
    ]

    return ProjectManagementState(
        plan=state.plan,
        task_progress=updated_records,
        assignments=state.assignments,
        assignment_changes=state.assignment_changes,
        applied_delay_ids=state.applied_delay_ids,
        activity_history=state.activity_history,
        alerts=state.alerts,
        milestones=state.milestones,
        deliverables=state.deliverables,
    )
