from datetime import date, datetime, timezone
import re

from schemas.milestones import (
    Deliverable,
    DeliverableStatus,
    Milestone,
    MilestoneStatus,
)
from schemas.project_management import (
    ProjectManagementState,
    TaskProgress,
    TaskStatus,
)


def _next_id(existing_ids: list[str], prefix: str) -> str:
    max_num = 0
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    for eid in existing_ids:
        match = pattern.match(eid)
        if match:
            max_num = max(max_num, int(match.group(1)))
    return f"{prefix}{max_num + 1}"


def _validate_task_ids(state: ProjectManagementState, task_ids: list[int]) -> list[int]:
    plan_task_ids = {t.task_id for t in state.plan.tasks}
    seen: set[int] = set()
    cleaned: list[int] = []
    for tid in task_ids:
        if isinstance(tid, bool) or not isinstance(tid, int) or tid <= 0:
            raise ValueError(f"Invalid linked task ID: {tid!r}")
        if tid not in plan_task_ids:
            raise ValueError(f"Unknown task ID: {tid}")
        if tid not in seen:
            seen.add(tid)
            cleaned.append(tid)
    return cleaned


def _derive_linked_milestone_status(
    linked_task_ids: list[int],
    progress_by_id: dict[int, TaskProgress],
    requested_status: MilestoneStatus | None = None,
    existing_completed_at: datetime | None = None,
    now: datetime | None = None,
) -> tuple[MilestoneStatus, datetime | None]:
    """Resolve milestone status safely when linked tasks are present."""
    ts = now or datetime.now(timezone.utc)
    valid_records = [progress_by_id[tid] for tid in linked_task_ids if tid in progress_by_id]

    if not valid_records:
        final_status = requested_status or MilestoneStatus.UPCOMING
        if final_status == MilestoneStatus.COMPLETED:
            return final_status, existing_completed_at or ts
        return final_status, None

    incomplete_ids = [r.task_id for r in valid_records if r.status != TaskStatus.COMPLETED]
    all_completed = len(incomplete_ids) == 0

    if requested_status == MilestoneStatus.COMPLETED and not all_completed:
        raise ValueError(
            f"Cannot complete milestone: linked task(s) {incomplete_ids} are not completed"
        )

    if all_completed:
        return MilestoneStatus.COMPLETED, existing_completed_at or ts

    any_started = any(r.status != TaskStatus.PENDING for r in valid_records)
    if requested_status == MilestoneStatus.IN_PROGRESS or any_started:
        return MilestoneStatus.IN_PROGRESS, None

    return MilestoneStatus.UPCOMING, None


def sync_milestones_with_progress(
    milestones: list[Milestone],
    task_progress: list[TaskProgress],
    *,
    now: datetime | None = None,
) -> list[Milestone]:
    """Synchronize task-linked milestones when task execution progress changes."""
    if not milestones:
        return milestones

    ts = now or datetime.now(timezone.utc)
    progress_by_id = {p.task_id: p for p in task_progress}
    updated: list[Milestone] = []

    for milestone in milestones:
        valid_ids = [tid for tid in milestone.linked_task_ids if tid in progress_by_id]
        if not valid_ids:
            updated.append(milestone)
            continue

        new_status, new_completed_at = _derive_linked_milestone_status(
            linked_task_ids=valid_ids,
            progress_by_id=progress_by_id,
            requested_status=None,
            existing_completed_at=milestone.completed_at,
            now=ts,
        )
        if new_status != milestone.status or new_completed_at != milestone.completed_at:
            updated.append(
                milestone.model_copy(
                    update={
                        "status": new_status,
                        "completed_at": new_completed_at,
                        "updated_at": ts,
                    }
                )
            )
        else:
            updated.append(milestone)
    return updated


def create_milestone(
    state: ProjectManagementState,
    *,
    title: str,
    description: str = "",
    target_week: int | None = None,
    target_date: date | None = None,
    linked_task_ids: list[int] | None = None,
    status: MilestoneStatus | None = None,
    now: datetime | None = None,
) -> tuple[ProjectManagementState, Milestone]:
    ts = now or datetime.now(timezone.utc)
    cleaned_tasks = _validate_task_ids(state, linked_task_ids or [])
    progress_by_id = {p.task_id: p for p in state.task_progress}

    if cleaned_tasks:
        resolved_status, completed_at = _derive_linked_milestone_status(
            linked_task_ids=cleaned_tasks,
            progress_by_id=progress_by_id,
            requested_status=status,
            now=ts,
        )
    else:
        resolved_status = status or MilestoneStatus.UPCOMING
        completed_at = ts if resolved_status == MilestoneStatus.COMPLETED else None

    milestone = Milestone(
        milestone_id=_next_id([m.milestone_id for m in state.milestones], "M"),
        title=title,
        description=description.strip(),
        target_week=target_week,
        target_date=target_date,
        linked_task_ids=cleaned_tasks,
        status=resolved_status,
        completed_at=completed_at,
        created_at=ts,
        updated_at=ts,
    )
    updated_state = state.model_copy(
        update={"milestones": [*state.milestones, milestone]}
    )
    return updated_state, milestone


def update_milestone(
    state: ProjectManagementState,
    milestone_id: str,
    *,
    title: str | None = None,
    description: str | None = None,
    target_week: int | None = None,
    clear_target_week: bool = False,
    target_date: date | None = None,
    clear_target_date: bool = False,
    linked_task_ids: list[int] | None = None,
    status: MilestoneStatus | None = None,
    now: datetime | None = None,
) -> tuple[ProjectManagementState, Milestone]:
    ts = now or datetime.now(timezone.utc)
    existing = next((m for m in state.milestones if m.milestone_id == milestone_id), None)
    if existing is None:
        raise FileNotFoundError(f"Milestone '{milestone_id}' not found")

    next_tasks = (
        _validate_task_ids(state, linked_task_ids)
        if linked_task_ids is not None
        else list(existing.linked_task_ids)
    )
    progress_by_id = {p.task_id: p for p in state.task_progress}
    valid_existing_tasks = [tid for tid in next_tasks if tid in progress_by_id]

    if valid_existing_tasks:
        derived_request = (
            status
            if status is not None
            else (None if existing.status == MilestoneStatus.COMPLETED else existing.status)
        )
        resolved_status, completed_at = _derive_linked_milestone_status(
            linked_task_ids=valid_existing_tasks,
            progress_by_id=progress_by_id,
            requested_status=derived_request,
            existing_completed_at=existing.completed_at,
            now=ts,
        )
    else:
        resolved_status = status if status is not None else existing.status
        if resolved_status == MilestoneStatus.COMPLETED:
            completed_at = existing.completed_at or ts
        else:
            completed_at = None

    next_target_week = None if clear_target_week else (
        target_week if target_week is not None else existing.target_week
    )
    next_target_date = None if clear_target_date else (
        target_date if target_date is not None else existing.target_date
    )

    updated = Milestone(
        milestone_id=existing.milestone_id,
        title=title if title is not None else existing.title,
        description=description.strip() if description is not None else existing.description,
        target_week=next_target_week,
        target_date=next_target_date,
        linked_task_ids=next_tasks,
        status=resolved_status,
        completed_at=completed_at,
        created_at=existing.created_at,
        updated_at=ts,
    )
    updated_milestones = [
        updated if m.milestone_id == milestone_id else m
        for m in state.milestones
    ]
    return state.model_copy(update={"milestones": updated_milestones}), updated


def delete_milestone(
    state: ProjectManagementState,
    milestone_id: str,
) -> ProjectManagementState:
    if not any(m.milestone_id == milestone_id for m in state.milestones):
        raise FileNotFoundError(f"Milestone '{milestone_id}' not found")

    remaining = [m for m in state.milestones if m.milestone_id != milestone_id]
    # Clear dangling milestone reference on linked deliverables cleanly
    updated_deliverables = [
        d.model_copy(update={"milestone_id": None})
        if d.milestone_id == milestone_id
        else d
        for d in state.deliverables
    ]
    return state.model_copy(
        update={
            "milestones": remaining,
            "deliverables": updated_deliverables,
        }
    )


def _deliverable_timestamps(
    *,
    status: DeliverableStatus,
    existing_submitted: datetime | None,
    existing_accepted: datetime | None,
    now: datetime,
) -> tuple[datetime | None, datetime | None]:
    if status in (DeliverableStatus.PENDING, DeliverableStatus.IN_PROGRESS):
        return None, None
    if status == DeliverableStatus.SUBMITTED:
        return existing_submitted or now, None
    # ACCEPTED
    return existing_submitted or now, existing_accepted or now


def create_deliverable(
    state: ProjectManagementState,
    *,
    title: str,
    description: str = "",
    category: str = "",
    milestone_id: str | None = None,
    linked_task_ids: list[int] | None = None,
    due_week: int | None = None,
    due_date: date | None = None,
    status: DeliverableStatus = DeliverableStatus.PENDING,
    now: datetime | None = None,
) -> tuple[ProjectManagementState, Deliverable]:
    ts = now or datetime.now(timezone.utc)
    cleaned_tasks = _validate_task_ids(state, linked_task_ids or [])

    clean_milestone_id = milestone_id.strip() if isinstance(milestone_id, str) and milestone_id.strip() else None
    if clean_milestone_id is not None and not any(
        m.milestone_id == clean_milestone_id for m in state.milestones
    ):
        raise ValueError(f"Unknown milestone ID: {clean_milestone_id}")

    submitted_at, accepted_at = _deliverable_timestamps(
        status=status,
        existing_submitted=None,
        existing_accepted=None,
        now=ts,
    )

    deliverable = Deliverable(
        deliverable_id=_next_id([d.deliverable_id for d in state.deliverables], "D"),
        title=title,
        description=description.strip(),
        category=category,
        milestone_id=clean_milestone_id,
        linked_task_ids=cleaned_tasks,
        due_week=due_week,
        due_date=due_date,
        status=status,
        submitted_at=submitted_at,
        accepted_at=accepted_at,
        created_at=ts,
        updated_at=ts,
    )
    updated_state = state.model_copy(
        update={"deliverables": [*state.deliverables, deliverable]}
    )
    return updated_state, deliverable


def update_deliverable(
    state: ProjectManagementState,
    deliverable_id: str,
    *,
    title: str | None = None,
    description: str | None = None,
    category: str | None = None,
    milestone_id: str | None = None,
    clear_milestone: bool = False,
    linked_task_ids: list[int] | None = None,
    due_week: int | None = None,
    clear_due_week: bool = False,
    due_date: date | None = None,
    clear_due_date: bool = False,
    status: DeliverableStatus | None = None,
    now: datetime | None = None,
) -> tuple[ProjectManagementState, Deliverable]:
    ts = now or datetime.now(timezone.utc)
    existing = next((d for d in state.deliverables if d.deliverable_id == deliverable_id), None)
    if existing is None:
        raise FileNotFoundError(f"Deliverable '{deliverable_id}' not found")

    next_tasks = (
        _validate_task_ids(state, linked_task_ids)
        if linked_task_ids is not None
        else list(existing.linked_task_ids)
    )

    if clear_milestone:
        next_milestone_id = None
    elif milestone_id is not None:
        cleaned = milestone_id.strip() if isinstance(milestone_id, str) and milestone_id.strip() else None
        if cleaned is not None and not any(m.milestone_id == cleaned for m in state.milestones):
            raise ValueError(f"Unknown milestone ID: {cleaned}")
        next_milestone_id = cleaned
    else:
        next_milestone_id = existing.milestone_id

    next_status = status if status is not None else existing.status
    submitted_at, accepted_at = _deliverable_timestamps(
        status=next_status,
        existing_submitted=existing.submitted_at,
        existing_accepted=existing.accepted_at,
        now=ts,
    )

    next_due_week = None if clear_due_week else (
        due_week if due_week is not None else existing.due_week
    )
    next_due_date = None if clear_due_date else (
        due_date if due_date is not None else existing.due_date
    )

    updated = Deliverable(
        deliverable_id=existing.deliverable_id,
        title=title if title is not None else existing.title,
        description=description.strip() if description is not None else existing.description,
        category=category if category is not None else existing.category,
        milestone_id=next_milestone_id,
        linked_task_ids=next_tasks,
        due_week=next_due_week,
        due_date=next_due_date,
        status=next_status,
        submitted_at=submitted_at,
        accepted_at=accepted_at,
        created_at=existing.created_at,
        updated_at=ts,
    )
    updated_list = [
        updated if d.deliverable_id == deliverable_id else d
        for d in state.deliverables
    ]
    return state.model_copy(update={"deliverables": updated_list}), updated


def delete_deliverable(
    state: ProjectManagementState,
    deliverable_id: str,
) -> ProjectManagementState:
    if not any(d.deliverable_id == deliverable_id for d in state.deliverables):
        raise FileNotFoundError(f"Deliverable '{deliverable_id}' not found")
    remaining = [d for d in state.deliverables if d.deliverable_id != deliverable_id]
    return state.model_copy(update={"deliverables": remaining})


def serialize_milestone(
    milestone: Milestone,
    state: ProjectManagementState,
) -> dict:
    tasks_by_id = {t.task_id: t for t in state.plan.tasks}
    progress_by_id = {p.task_id: p for p in state.task_progress}

    linked_tasks = []
    completed_count = 0
    total_hours = 0.0
    weighted_sum = 0.0

    for tid in milestone.linked_task_ids:
        task = tasks_by_id.get(tid)
        prog = progress_by_id.get(tid)
        if task is None or prog is None:
            continue
        if prog.status == TaskStatus.COMPLETED:
            completed_count += 1
        total_hours += task.estimated_hours
        weighted_sum += task.estimated_hours * prog.progress_percent
        linked_tasks.append({
            "task_id": tid,
            "title": task.title,
            "status": prog.status.value,
            "progress_percent": prog.progress_percent,
        })

    if linked_tasks and total_hours > 0:
        progress_percent = round(weighted_sum / total_hours, 1)
    elif milestone.status == MilestoneStatus.COMPLETED:
        progress_percent = 100.0
    else:
        progress_percent = 0.0

    linked_deliverable_count = sum(
        1 for d in state.deliverables if d.milestone_id == milestone.milestone_id
    )

    return {
        **milestone.model_dump(mode="json"),
        "linked_tasks": linked_tasks,
        "completed_task_count": completed_count,
        "total_linked_tasks": len(linked_tasks),
        "progress_percent": progress_percent,
        "deliverable_count": linked_deliverable_count,
    }


def serialize_deliverable(
    deliverable: Deliverable,
    state: ProjectManagementState,
) -> dict:
    tasks_by_id = {t.task_id: t for t in state.plan.tasks}
    progress_by_id = {p.task_id: p for p in state.task_progress}
    milestones_by_id = {m.milestone_id: m for m in state.milestones}

    linked_tasks = []
    for tid in deliverable.linked_task_ids:
        task = tasks_by_id.get(tid)
        prog = progress_by_id.get(tid)
        if task is None or prog is None:
            continue
        linked_tasks.append({
            "task_id": tid,
            "title": task.title,
            "status": prog.status.value,
            "progress_percent": prog.progress_percent,
        })

    milestone = (
        milestones_by_id.get(deliverable.milestone_id)
        if deliverable.milestone_id
        else None
    )

    return {
        **deliverable.model_dump(mode="json"),
        "milestone_title": milestone.title if milestone else None,
        "linked_tasks": linked_tasks,
    }


def summarize_milestones_and_deliverables(state: ProjectManagementState) -> dict:
    milestones = [serialize_milestone(m, state) for m in state.milestones]
    deliverables = [serialize_deliverable(d, state) for d in state.deliverables]

    m_counts = {s.value: 0 for s in MilestoneStatus}
    for m in state.milestones:
        m_counts[m.status.value] += 1

    d_counts = {s.value: 0 for s in DeliverableStatus}
    for d in state.deliverables:
        d_counts[d.status.value] += 1

    next_milestone = next(
        (m for m in milestones if m["status"] != MilestoneStatus.COMPLETED.value),
        None,
    )

    return {
        "milestones": {
            "total": len(milestones),
            "upcoming": m_counts[MilestoneStatus.UPCOMING.value],
            "in_progress": m_counts[MilestoneStatus.IN_PROGRESS.value],
            "completed": m_counts[MilestoneStatus.COMPLETED.value],
        },
        "deliverables": {
            "total": len(deliverables),
            "pending": d_counts[DeliverableStatus.PENDING.value],
            "in_progress": d_counts[DeliverableStatus.IN_PROGRESS.value],
            "submitted": d_counts[DeliverableStatus.SUBMITTED.value],
            "accepted": d_counts[DeliverableStatus.ACCEPTED.value],
        },
        "next_milestone": next_milestone,
    }
