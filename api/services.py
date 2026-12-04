from datetime import datetime, timezone
import math

from schemas.employee import Employee
from schemas.final_report import FinalProjectReport
from schemas.project_management import TaskStatus
from schemas.work_schedule import WorkSchedule
from utils.management_initializer import initialize_management_state
from utils.milestone_engine import summarize_milestones_and_deliverables
from utils.monitoring_engine import analyze_team_workload, summarize_alerts
from utils.plan_validator import validate_final_report
from utils.project_management_engine import calculate_project_progress
from utils.work_scheduler import schedule_and_assign_tasks

from api.records import SessionRecord
from api.session_names import validate_session_name


def create_management_session(
    store,
    name: str,
    report: FinalProjectReport,
    project_id: int | None = None,
) -> SessionRecord:
    name = validate_session_name(name)
    validate_final_report(report)
    try:
        store.get_session(name)
    except FileNotFoundError:
        pass
    else:
        raise FileExistsError(
            f"Session '{name}' already exists. Resume it instead of overwriting it."
        )

    if hasattr(store, "list_effective_employees"):
        employees = store.list_effective_employees(project_id=project_id)
    else:
        employees = store.list_employees()
    if not employees:
        raise ValueError("No employees are available to assign work.")

    work_schedule, assignment_report = schedule_and_assign_tasks(
        plan=report.project_plan,
        employees=employees,
    )
    management_state = initialize_management_state(
        plan=report.project_plan,
        assignments=assignment_report.assignments,
    )
    return store.save_session(
        name,
        management_state,
        work_schedule,
        project_id=project_id,
    )


def resolve_project_report(store, project_id: int | None) -> tuple[int, FinalProjectReport]:
    if project_id is not None:
        project = store.get_project(project_id)
        if project.final_report is None:
            raise ValueError(f"Project {project_id} has no planning report yet.")
        return project.id, project.final_report

    projects = store.list_projects()
    for project in reversed(projects):
        if project.final_report is not None:
            return project.id, project.final_report
    raise FileNotFoundError(
        "No planned project is available. Run AI Planning Studio first."
    )


def session_report(store, session: SessionRecord) -> FinalProjectReport | None:
    if session.project_id is not None:
        try:
            project = store.get_project(session.project_id)
        except FileNotFoundError:
            project = None
        if project and project.final_report is not None:
            return project.final_report

    projects = store.list_projects()
    for project in projects:
        if (
            project.final_report
            and project.final_report.project_plan.project_name
            == session.management_state.plan.project_name
        ):
            return project.final_report
    return None


def build_overview(
    session: SessionRecord,
    employee_count: int,
    *,
    employees: list[Employee] | None = None,
) -> dict:
    state = session.management_state
    schedule = session.work_schedule
    progress_records = state.task_progress
    total = len(progress_records)
    counts = {
        status.value: sum(item.status == status for item in progress_records)
        for status in TaskStatus
    }
    overall = calculate_project_progress(state.plan, progress_records)
    actual_hours_total = round(
        sum(item.actual_hours_spent for item in progress_records), 1
    )
    plan_by_id = {task.task_id: task for task in state.plan.tasks}
    delayed_items = [
        item
        for item in progress_records
        if item.status != TaskStatus.COMPLETED
        and (
            bool(item.delays)
            or item.actual_hours_spent > plan_by_id[item.task_id].estimated_hours
        )
    ]
    at_risk = len({
        *(item.task_id for item in progress_records if item.status == TaskStatus.BLOCKED),
        *(item.task_id for item in delayed_items),
    })
    assigned = {}
    task_collaborators = {}
    for item in state.assignments:
        if item.task_id not in assigned:
            assigned[item.task_id] = item
        if item.task_id not in task_collaborators:
            task_collaborators[item.task_id] = []
        task_collaborators[item.task_id].append(item)

    scheduled_range_by_task: dict[int, tuple[int, int]] = {}
    for st in schedule.scheduled_tasks:
        prev = scheduled_range_by_task.get(st.task_id)
        if prev is None:
            scheduled_range_by_task[st.task_id] = (st.start_week, st.completion_week)
        else:
            scheduled_range_by_task[st.task_id] = (
                min(prev[0], st.start_week),
                max(prev[1], st.completion_week),
            )

    def _task_owner(task_id: int) -> tuple[str, str]:
        collaborators = task_collaborators.get(task_id, [])
        owner = ", ".join(c.employee_name for c in collaborators) if collaborators else "Unassigned"
        initials = "".join(part[0] for part in owner.split()[:2]).upper() or "?"
        return owner, initials

    status_rank = {
        TaskStatus.BLOCKED: 0,
        TaskStatus.IN_PROGRESS: 1,
        TaskStatus.PENDING: 2,
        TaskStatus.COMPLETED: 3,
    }
    priority_rank = {"high": 0, "medium": 1, "low": 2}
    priority_tasks = sorted(
        progress_records,
        key=lambda item: (
            status_rank.get(item.status, 9),
            0 if (item.delays or item.actual_hours_spent > plan_by_id[item.task_id].estimated_hours) else 1,
            priority_rank.get((plan_by_id[item.task_id].priority or "").strip().casefold(), 3),
            scheduled_range_by_task.get(item.task_id, (9999, 9999))[1],
            -plan_by_id[item.task_id].estimated_hours,
        ),
    )[:6]

    colors = ["violet", "blue", "green", "orange"]
    tasks = []
    for index, item in enumerate(priority_tasks):
        task = plan_by_id[item.task_id]
        owner, initials = _task_owner(task.task_id)
        due = _due_label(schedule, item.task_id)
        sched_range = scheduled_range_by_task.get(task.task_id)
        task_delay_hours = round(sum(d.delay_hours for d in item.delays), 1)
        tasks.append({
            "id": f"{task.task_id:02d}",
            "task_id": task.task_id,
            "title": task.title,
            "owner": owner,
            "initials": initials,
            "color": colors[index % len(colors)],
            "status": _status_label(item.status),
            "progress": item.progress_percent,
            "due": due,
            "priority": task.priority,
            "estimated_hours": task.estimated_hours,
            "actual_hours_spent": item.actual_hours_spent,
            "delay_hours": task_delay_hours,
            "start_week": sched_range[0] if sched_range else None,
            "completion_week": sched_range[1] if sched_range else None,
        })

    delay_hours = sum(
        delay.delay_hours
        for item in progress_records
        for delay in item.delays
    )
    assigned_ratio = (len(assigned) / total * 100) if total else 0
    schedule_score = max(40.0, 100.0 - min(50.0, delay_hours * 2))
    resource_score = max(40.0, min(100.0, assigned_ratio))
    health_score = round((schedule_score + overall + resource_score) / 3)
    if counts[TaskStatus.BLOCKED.value]:
        status_label = "Needs attention"
        health_label = "Watch closely"
    elif delay_hours:
        status_label = "Delayed"
        health_label = "Recovery needed"
    elif overall >= 70:
        status_label = "On track"
        health_label = "Looking good"
    else:
        status_label = "In progress"
        health_label = "Looking good"

    activities = []
    for item in progress_records:
        for delay in item.delays[-2:]:
            activities.append({
                "title": f"Delay recorded on task {item.task_id}",
                "detail": delay.reason,
                "time": _relative_time(delay.recorded_at),
                "color": "orange",
            })
    for change in state.assignment_changes[-3:]:
        activities.append({
            "title": f"Task {change.task_id} reassigned",
            "detail": change.reason,
            "time": _relative_time(change.changed_at),
            "color": "violet",
        })
    for item in progress_records:
        if item.status != TaskStatus.PENDING:
            activities.append({
                "title": f"Task {item.task_id} is {_status_label(item.status).lower()}",
                "detail": f"{plan_by_id[item.task_id].title} · {item.progress_percent:.0f}% complete",
                "time": _relative_time(item.updated_at),
                "color": "blue",
            })
    activities = activities[:6]

    progress_by_id = {item.task_id: item for item in progress_records}
    upcoming_tasks = []
    for task_id, (s_week, c_week) in sorted(
        scheduled_range_by_task.items(),
        key=lambda pair: (pair[1][0], pair[1][1], pair[0]),
    ):
        prog = progress_by_id.get(task_id)
        task = plan_by_id.get(task_id)
        if task is None or prog is None or prog.status == TaskStatus.COMPLETED:
            continue
        owner, _ = _task_owner(task_id)
        upcoming_tasks.append({
            "task_id": task_id,
            "title": task.title,
            "owner": owner,
            "start_week": s_week,
            "completion_week": c_week,
            "status": _status_label(prog.status),
            "progress": prog.progress_percent,
        })
        if len(upcoming_tasks) >= 4:
            break

    delayed_summary = []
    for item in delayed_items[:4]:
        task = plan_by_id[item.task_id]
        owner, _ = _task_owner(item.task_id)
        delayed_summary.append({
            "task_id": item.task_id,
            "title": task.title,
            "owner": owner,
            "delay_hours": round(sum(d.delay_hours for d in item.delays), 1),
            "actual_hours_spent": item.actual_hours_spent,
            "estimated_hours": task.estimated_hours,
            "due": _due_label(schedule, item.task_id),
        })

    workload_raw = (
        analyze_team_workload(schedule, employees)
        if employees is not None
        else {
            "members": [],
            "overloaded_count": 0,
            "imbalance_detected": False,
            "imbalance_detail": None,
        }
    )
    workload_members = [
        {
            k: v
            for k, v in member.items()
            if not k.startswith("_")
        }
        for member in workload_raw["members"]
    ]

    completion_week = _max_week(schedule)

    return {
        "session_name": session.name,
        "project": {
            "name": state.plan.project_name,
            "summary": state.plan.project_summary,
            "total_estimated_hours": state.plan.total_estimated_hours,
            "status_label": status_label,
            "risks": state.plan.risks,
        },
        "progress": {
            "overall_percent": overall,
            "total_tasks": total,
            "completed": counts[TaskStatus.COMPLETED.value],
            "in_progress": counts[TaskStatus.IN_PROGRESS.value],
            "pending": counts[TaskStatus.PENDING.value],
            "blocked": counts[TaskStatus.BLOCKED.value],
            "at_risk": at_risk,
            "actual_hours_spent": actual_hours_total,
        },
        "health": {
            "score": health_score,
            "label": health_label,
            "schedule": round(schedule_score),
            "delivery": round(overall),
            "resources": round(resource_score),
        },
        "schedule_summary": {
            "completion_week": completion_week,
            "scheduled_task_count": len(scheduled_range_by_task),
            "unscheduled_task_count": len(schedule.unscheduled_tasks),
            "delayed_task_count": len(delayed_items),
            "total_delay_hours": round(delay_hours, 1),
            "upcoming_tasks": upcoming_tasks,
            "delayed_tasks": delayed_summary,
        },
        "team_workload": {
            "members": workload_members,
            "overloaded_count": workload_raw["overloaded_count"],
            "imbalance_detected": workload_raw["imbalance_detected"],
            "imbalance_detail": workload_raw["imbalance_detail"],
        },
        "monitoring": summarize_alerts(state.alerts).model_dump(mode="json"),
        "milestones_summary": summarize_milestones_and_deliverables(state),
        "chart": _progress_chart(state, schedule),
        "priority_tasks": tasks,
        "activities": activities,
        "team_size": employee_count,
        "completion_week": completion_week,
    }


def serialize_tasks(session: SessionRecord) -> list[dict]:
    state = session.management_state
    schedule = session.work_schedule
    task_collaborators = {}
    for item in state.assignments:
        if item.task_id not in task_collaborators:
            task_collaborators[item.task_id] = []
        task_collaborators[item.task_id].append({
            "employee_id": item.employee_id,
            "employee_name": item.employee_name,
        })

    progress_by_id = {item.task_id: item for item in state.task_progress}
    scheduled = {item.task_id: item for item in schedule.scheduled_tasks}
    colors = ["violet", "blue", "green", "orange"]
    rows = []
    for index, task in enumerate(state.plan.tasks):
        progress = progress_by_id[task.task_id]
        collaborators = task_collaborators.get(task.task_id, [])
        if collaborators:
            owner = ", ".join(c["employee_name"] for c in collaborators)
            primary_id = collaborators[0]["employee_id"]
        else:
            owner = "Unassigned"
            primary_id = None
        initials = "".join(part[0] for part in owner.split()[:2]).upper() or "?"
        scheduled_task = scheduled.get(task.task_id)
        rows.append({
            "task_id": task.task_id,
            "title": task.title,
            "description": task.description,
            "required_skills": task.required_skills,
            "estimated_hours": task.estimated_hours,
            "priority": task.priority,
            "dependencies": task.dependencies,
            "status": progress.status.value,
            "status_label": _status_label(progress.status),
            "progress_percent": progress.progress_percent,
            "actual_hours_spent": progress.actual_hours_spent,
            "completed_work": progress.completed_work,
            "remaining_work": progress.remaining_work,
            "blockers": list(progress.blockers),
            "comment": progress.comment,
            "updated_at": (
                progress.updated_at.isoformat() if progress.updated_at else None
            ),
            "owner": owner,
            "employee_id": primary_id,
            "collaborators": collaborators,
            "initials": initials,
            "color": colors[index % len(colors)],
            "start_week": scheduled_task.start_week if scheduled_task else None,
            "completion_week": (
                scheduled_task.completion_week if scheduled_task else None
            ),
            "due": _due_label(schedule, task.task_id),
            "delays": [
                delay.model_dump(mode="json") for delay in progress.delays
            ],
        })
    return rows


def _status_label(status: TaskStatus) -> str:
    return {
        TaskStatus.PENDING: "Pending",
        TaskStatus.IN_PROGRESS: "In progress",
        TaskStatus.BLOCKED: "Blocked",
        TaskStatus.COMPLETED: "Completed",
    }[status]


def _max_week(schedule: WorkSchedule) -> int | None:
    if not schedule.scheduled_tasks:
        return None
    return max(task.completion_week for task in schedule.scheduled_tasks)


def _due_label(schedule: WorkSchedule, task_id: int) -> str:
    for task in schedule.scheduled_tasks:
        if task.task_id == task_id:
            return f"Week {task.completion_week}"
    return "Unscheduled"


def _relative_time(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    seconds = max(0, int((datetime.now(timezone.utc) - value).total_seconds()))
    if seconds < 60:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min ago"
    hours = minutes // 60
    if hours < 48:
        return f"{hours} hour ago" if hours == 1 else f"{hours} hours ago"
    days = hours // 24
    return f"{days} days ago"


def _progress_chart(state, schedule: WorkSchedule) -> list[dict]:
    tasks = {task.task_id: task for task in state.plan.tasks}
    progress = {item.task_id: item for item in state.task_progress}
    total_hours = sum(
        task.estimated_hours
        for task in state.plan.tasks
        if not isinstance(task.estimated_hours, bool)
        and isinstance(task.estimated_hours, (int, float))
        and math.isfinite(task.estimated_hours)
        and task.estimated_hours > 0
    )
    max_week = _max_week(schedule) or 1
    weeks = max(max_week, 1)

    # Deduplicate scheduled tasks by task_id to prevent double-counting
    scheduled_by_task = {}
    for scheduled in schedule.scheduled_tasks:
        if scheduled.task_id not in scheduled_by_task:
            scheduled_by_task[scheduled.task_id] = {
                "start_week": scheduled.start_week,
                "completion_week": scheduled.completion_week,
            }
        else:
            scheduled_by_task[scheduled.task_id]["start_week"] = min(
                scheduled_by_task[scheduled.task_id]["start_week"], scheduled.start_week
            )
            scheduled_by_task[scheduled.task_id]["completion_week"] = max(
                scheduled_by_task[scheduled.task_id]["completion_week"], scheduled.completion_week
            )

    points = []
    for week in range(1, weeks + 1):
        planned_hours = 0.0
        actual_hours = 0.0
        for task_id, sched in scheduled_by_task.items():
            task = tasks.get(task_id)
            if task is None:
                continue
            if sched["completion_week"] <= week:
                planned_hours += task.estimated_hours
            if sched["start_week"] <= week:
                item = progress.get(task_id)
                if item:
                    actual_hours += (
                        task.estimated_hours * item.progress_percent / 100
                    )
        points.append({
            "week": f"W{week}",
            "planned": round(planned_hours / total_hours * 100, 1) if total_hours > 0 else 0.0,
            "actual": round(actual_hours / total_hours * 100, 1) if total_hours > 0 else 0.0,
        })
    return points
