from dataclasses import dataclass
from datetime import datetime, timezone
import math

from schemas.employee import Employee
from schemas.monitoring import (
    AlertSeverity,
    AlertStatus,
    AlertType,
    MonitoringReport,
    MonitoringSummary,
    ProjectAlert,
)
from schemas.project_management import ProjectManagementState, TaskStatus
from schemas.work_schedule import WorkSchedule

DEFAULT_STALL_THRESHOLD_HOURS = 72.0


@dataclass(frozen=True)
class AlertCandidate:
    alert_key: str
    alert_type: AlertType
    severity: AlertSeverity
    title: str
    description: str
    task_id: int | None = None
    task_title: str | None = None
    employee_id: str | None = None
    employee_name: str | None = None


def _ensure_utc(value: datetime) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _severity_rank(severity: AlertSeverity) -> int:
    return {
        AlertSeverity.CRITICAL: 0,
        AlertSeverity.HIGH: 1,
        AlertSeverity.MEDIUM: 2,
        AlertSeverity.LOW: 3,
    }[severity]


def _status_rank(status: AlertStatus) -> int:
    return {
        AlertStatus.ACTIVE: 0,
        AlertStatus.ACKNOWLEDGED: 1,
        AlertStatus.RESOLVED: 2,
    }[status]


def summarize_alerts(alerts: list[ProjectAlert]) -> MonitoringSummary:
    counts_by_severity = {sev.value: 0 for sev in AlertSeverity}
    active = 0
    acknowledged = 0
    resolved = 0

    for alert in alerts:
        if alert.status == AlertStatus.ACTIVE:
            active += 1
            counts_by_severity[alert.severity.value] += 1
        elif alert.status == AlertStatus.ACKNOWLEDGED:
            acknowledged += 1
            counts_by_severity[alert.severity.value] += 1
        elif alert.status == AlertStatus.RESOLVED:
            resolved += 1

    return MonitoringSummary(
        total_alerts=len(alerts),
        active=active,
        acknowledged=acknowledged,
        resolved=resolved,
        by_severity=counts_by_severity,
    )


def analyze_team_workload(
    work_schedule: WorkSchedule,
    employees: list[Employee],
) -> dict:
    """Compute per-member workload, overload status, and team imbalance from schedule & capacity."""
    weekly_allocated_by_emp: dict[str, dict[int, float]] = {}
    task_ids_by_emp: dict[str, set[int]] = {}
    for scheduled in work_schedule.scheduled_tasks:
        task_ids_by_emp.setdefault(scheduled.employee_id, set()).add(scheduled.task_id)
        emp_weeks = weekly_allocated_by_emp.setdefault(scheduled.employee_id, {})
        for alloc in scheduled.weekly_allocations:
            emp_weeks[alloc.week] = round(
                emp_weeks.get(alloc.week, 0.0) + alloc.allocated_hours, 2
            )

    horizon_weeks = (
        max(st.completion_week for st in work_schedule.scheduled_tasks)
        if work_schedule.scheduled_tasks
        else 1
    )

    members: list[dict] = []
    available_utils: list[tuple[float, float, float, Employee]] = []

    for employee in employees:
        emp_id = employee.employee_id
        week_hours = weekly_allocated_by_emp.get(emp_id, {})
        overloaded_weeks: list[int] = []
        overload_descriptions: list[str] = []
        worst_ratio = 0.0
        has_zero_cap_overload = False

        for week, allocated in sorted(week_hours.items()):
            available = employee.weekly_capacity_hours
            if week == 1:
                available *= 1 - employee.current_workload_percent / 100.0
            available = round(available, 2)
            if allocated > available + 1e-6:
                overloaded_weeks.append(week)
                overload_descriptions.append(
                    f"Week {week} ({allocated:g}h scheduled vs {available:g}h available)"
                )
                if available <= 0:
                    has_zero_cap_overload = True
                else:
                    worst_ratio = max(worst_ratio, allocated / available)

        total_capacity = 0.0
        for week in range(1, horizon_weeks + 1):
            week_cap = employee.weekly_capacity_hours
            if week == 1:
                week_cap *= 1 - employee.current_workload_percent / 100.0
            total_capacity += max(0.0, week_cap)
        total_capacity = round(total_capacity, 2)

        scheduled_total = round(sum(week_hours.values()), 2)
        utilization_percent = (
            round(scheduled_total / total_capacity * 100, 1)
            if total_capacity > 0
            else None
        )
        if work_schedule.scheduled_tasks and total_capacity > 0:
            available_utils.append(
                (scheduled_total / total_capacity, scheduled_total, total_capacity, employee)
            )

        members.append({
            "employee_id": emp_id,
            "employee_name": employee.employee_name,
            "role": employee.role,
            "is_project_member": emp_id.startswith("TM"),
            "assigned_tasks": len(task_ids_by_emp.get(emp_id, set())),
            "scheduled_hours": scheduled_total,
            "capacity_hours": total_capacity,
            "utilization_percent": utilization_percent,
            "overloaded": bool(overloaded_weeks),
            "overloaded_weeks": overloaded_weeks,
            "_overload_descriptions": overload_descriptions,
            "_has_zero_cap_overload": has_zero_cap_overload,
            "_worst_ratio": worst_ratio,
        })

    imbalance_detected = False
    imbalance_detail: str | None = None
    imbalance_spread = 0.0
    imbalance_max_emp: Employee | None = None

    if len(available_utils) >= 2:
        available_utils.sort(key=lambda item: (item[0], item[1]))
        min_util, min_hours, min_cap, min_emp = available_utils[0]
        max_util, max_hours, max_cap, max_emp = available_utils[-1]
        spread = max_util - min_util
        if spread >= 0.40 and max_hours >= 8.0:
            imbalance_detected = True
            imbalance_spread = spread
            imbalance_max_emp = max_emp
            imbalance_detail = (
                f"Scheduled utilization varies by {spread * 100:.0f}% across available team members: "
                f"{max_emp.employee_name} is at {max_util * 100:.0f}% ({max_hours:g}h/{max_cap:g}h) "
                f"while {min_emp.employee_name} is at {min_util * 100:.0f}% ({min_hours:g}h/{min_cap:g}h)."
            )

    members.sort(
        key=lambda m: (
            not m["overloaded"],
            -(m["utilization_percent"] or 0.0),
            -m["scheduled_hours"],
            m["employee_name"],
        )
    )

    return {
        "members": members,
        "overloaded_count": sum(1 for m in members if m["overloaded"]),
        "imbalance_detected": imbalance_detected,
        "imbalance_detail": imbalance_detail,
        "_imbalance_spread": imbalance_spread,
        "_imbalance_max_emp": imbalance_max_emp,
    }


def evaluate_monitoring_rules(
    *,
    state: ProjectManagementState,
    work_schedule: WorkSchedule,
    employees: list[Employee],
    session_name: str,
    current_week: int | None = None,
    as_of: datetime | None = None,
    stall_threshold_hours: float = DEFAULT_STALL_THRESHOLD_HOURS,
) -> list[AlertCandidate]:
    """Deterministically evaluate project monitoring rules against verified workspace data."""
    if current_week is not None and (isinstance(current_week, bool) or current_week < 1):
        raise ValueError("current_week must be a positive integer")
    if (
        isinstance(stall_threshold_hours, bool)
        or not isinstance(stall_threshold_hours, (int, float))
        or not math.isfinite(stall_threshold_hours)
        or stall_threshold_hours <= 0
    ):
        raise ValueError("stall_threshold_hours must be a finite positive number")

    reference_time = _ensure_utc(as_of) if as_of is not None else datetime.now(timezone.utc)
    if reference_time is None:
        reference_time = datetime.now(timezone.utc)

    tasks_by_id = {task.task_id: task for task in state.plan.tasks}
    progress_by_id = {p.task_id: p for p in state.task_progress}
    employees_by_id = {emp.employee_id: emp for emp in employees}

    # Build primary owner / collaborator map from assignments
    owners_by_task: dict[int, list[tuple[str, str]]] = {}
    for assignment in state.assignments:
        owners_by_task.setdefault(assignment.task_id, []).append(
            (assignment.employee_id, assignment.employee_name)
        )

    # Deduplicated scheduled completion week per task
    completion_week_by_task: dict[int, int] = {}
    for scheduled in work_schedule.scheduled_tasks:
        existing_week = completion_week_by_task.get(scheduled.task_id)
        if existing_week is None or scheduled.completion_week > existing_week:
            completion_week_by_task[scheduled.task_id] = scheduled.completion_week

    # Map upstream task -> incomplete downstream dependents
    dependents_by_upstream: dict[int, list[int]] = {}
    for task in state.plan.tasks:
        prog = progress_by_id.get(task.task_id)
        if prog and prog.status == TaskStatus.COMPLETED:
            continue
        for dep_id in task.dependencies:
            dependents_by_upstream.setdefault(dep_id, []).append(task.task_id)

    candidates: list[AlertCandidate] = []

    # 1. Overdue tasks (only when an explicit project week is supplied)
    overdue_task_ids: set[int] = set()
    if current_week is not None:
        for task_id, completion_week in sorted(completion_week_by_task.items()):
            task = tasks_by_id.get(task_id)
            prog = progress_by_id.get(task_id)
            if task is None or prog is None or prog.status == TaskStatus.COMPLETED:
                continue
            if current_week > completion_week:
                overdue_task_ids.add(task_id)
                weeks_overdue = current_week - completion_week
                severity = (
                    AlertSeverity.CRITICAL
                    if weeks_overdue >= 2 or task.priority.casefold() == "high"
                    else AlertSeverity.HIGH
                )
                primary = owners_by_task.get(task_id, [(None, None)])[0]
                candidates.append(
                    AlertCandidate(
                        alert_key=f"overdue_task:T{task_id}",
                        alert_type=AlertType.OVERDUE_TASK,
                        severity=severity,
                        title=f"Overdue task: {task.title}",
                        description=(
                            f"Task T{task_id} was scheduled to finish in Week {completion_week} "
                            f"but is still {prog.status.value.replace('_', ' ')} at {prog.progress_percent:.0f}% "
                            f"in Week {current_week} ({weeks_overdue} week(s) overdue)."
                        ),
                        task_id=task_id,
                        task_title=task.title,
                        employee_id=primary[0],
                        employee_name=primary[1],
                    )
                )

    # 2. Blocked tasks
    for task in state.plan.tasks:
        prog = progress_by_id.get(task.task_id)
        if prog is None or prog.status != TaskStatus.BLOCKED:
            continue
        downstream = dependents_by_upstream.get(task.task_id, [])
        severity = (
            AlertSeverity.CRITICAL
            if task.priority.casefold() == "high" or len(downstream) > 0
            else AlertSeverity.HIGH
        )
        blocker_detail = (
            f"Blockers: {'; '.join(prog.blockers)}."
            if prog.blockers
            else "No blocker details recorded yet."
        )
        primary = owners_by_task.get(task.task_id, [(None, None)])[0]
        candidates.append(
            AlertCandidate(
                alert_key=f"blocked_task:T{task.task_id}",
                alert_type=AlertType.BLOCKED_TASK,
                severity=severity,
                title=f"Blocked task: {task.title}",
                description=(
                    f"Task T{task.task_id} is blocked at {prog.progress_percent:.0f}% progress. "
                    f"{blocker_detail}"
                ),
                task_id=task.task_id,
                task_title=task.title,
                employee_id=primary[0],
                employee_name=primary[1],
            )
        )

    # 3. Dependency bottlenecks (grouped by upstream incomplete bottleneck)
    for upstream_id, downstream_ids in sorted(dependents_by_upstream.items()):
        upstream_task = tasks_by_id.get(upstream_id)
        upstream_prog = progress_by_id.get(upstream_id)
        if (
            upstream_task is None
            or upstream_prog is None
            or upstream_prog.status == TaskStatus.COMPLETED
        ):
            continue

        downstream_active = [
            did
            for did in downstream_ids
            if progress_by_id.get(did) is not None
            and progress_by_id[did].status in (TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED)
        ]
        is_bottleneck = (
            upstream_prog.status == TaskStatus.BLOCKED
            or bool(upstream_prog.delays)
            or upstream_id in overdue_task_ids
            or bool(downstream_active)
            or upstream_prog.actual_hours_spent > upstream_task.estimated_hours
        )
        if not is_bottleneck:
            continue

        has_high_priority_downstream = any(
            tasks_by_id[did].priority.casefold() == "high"
            for did in downstream_ids
            if did in tasks_by_id
        )
        if upstream_prog.status == TaskStatus.BLOCKED and (
            len(downstream_ids) >= 2 or has_high_priority_downstream
        ):
            severity = AlertSeverity.CRITICAL
        elif (
            upstream_prog.status == TaskStatus.BLOCKED
            or upstream_id in overdue_task_ids
            or bool(downstream_active)
        ):
            severity = AlertSeverity.HIGH
        else:
            severity = AlertSeverity.MEDIUM

        downstream_labels = ", ".join(
            f"T{did} ({tasks_by_id[did].title})"
            for did in sorted(set(downstream_ids))
            if did in tasks_by_id
        )
        primary = owners_by_task.get(upstream_id, [(None, None)])[0]
        candidates.append(
            AlertCandidate(
                alert_key=f"dependency_bottleneck:T{upstream_id}",
                alert_type=AlertType.DEPENDENCY_BOTTLENECK,
                severity=severity,
                title=f"Dependency bottleneck on {upstream_task.title}",
                description=(
                    f"Incomplete prerequisite T{upstream_id} ({upstream_prog.status.value.replace('_', ' ')}, "
                    f"{upstream_prog.progress_percent:.0f}%) is constraining downstream task(s): {downstream_labels}."
                ),
                task_id=upstream_id,
                task_title=upstream_task.title,
                employee_id=primary[0],
                employee_name=primary[1],
            )
        )

    # 4. Workload overload & 5. Workload imbalance (shared calculation)
    workload_analysis = analyze_team_workload(work_schedule, employees)
    for member in workload_analysis["members"]:
        if not member["overloaded"]:
            continue
        severity = (
            AlertSeverity.CRITICAL
            if member["_has_zero_cap_overload"] or member["_worst_ratio"] >= 1.5
            else AlertSeverity.HIGH
        )
        candidates.append(
            AlertCandidate(
                alert_key=f"workload_overload:{member['employee_id']}",
                alert_type=AlertType.WORKLOAD_OVERLOAD,
                severity=severity,
                title=f"Workload overload: {member['employee_name']}",
                description=(
                    f"{member['employee_name']} exceeds weekly capacity in: "
                    f"{'; '.join(member['_overload_descriptions'])}."
                ),
                employee_id=member["employee_id"],
                employee_name=member["employee_name"],
            )
        )

    if workload_analysis["imbalance_detected"] and workload_analysis["_imbalance_max_emp"] is not None:
        spread = workload_analysis["_imbalance_spread"]
        max_emp = workload_analysis["_imbalance_max_emp"]
        severity = AlertSeverity.HIGH if spread >= 0.70 else AlertSeverity.MEDIUM
        candidates.append(
            AlertCandidate(
                alert_key=f"workload_imbalance:{session_name}",
                alert_type=AlertType.WORKLOAD_IMBALANCE,
                severity=severity,
                title="Team workload imbalance",
                description=workload_analysis["imbalance_detail"],
                employee_id=max_emp.employee_id,
                employee_name=max_emp.employee_name,
            )
        )

    # 6. Schedule delays (verifiable recorded delays, effort overrun, or final-week lag)
    for task in state.plan.tasks:
        prog = progress_by_id.get(task.task_id)
        if prog is None or prog.status == TaskStatus.COMPLETED:
            continue

        total_delay_hours = sum(d.delay_hours for d in prog.delays)
        hours_overrun = prog.actual_hours_spent > task.estimated_hours
        in_final_week_behind = (
            current_week is not None
            and completion_week_by_task.get(task.task_id) == current_week
            and prog.progress_percent < 50
        )

        if not (total_delay_hours > 0 or hours_overrun or in_final_week_behind):
            continue

        if prog.actual_hours_spent > task.estimated_hours * 1.5 or total_delay_hours >= 16:
            severity = AlertSeverity.CRITICAL
        elif hours_overrun or total_delay_hours >= 8:
            severity = AlertSeverity.HIGH
        else:
            severity = AlertSeverity.MEDIUM

        reasons: list[str] = []
        if total_delay_hours > 0:
            reasons.append(f"{total_delay_hours:g}h of recorded delay(s)")
        if hours_overrun:
            reasons.append(
                f"{prog.actual_hours_spent:g}h spent vs {task.estimated_hours:g}h estimated while at {prog.progress_percent:.0f}%"
            )
        if in_final_week_behind:
            reasons.append(
                f"in target completion Week {current_week} with only {prog.progress_percent:.0f}% completed"
            )

        primary = owners_by_task.get(task.task_id, [(None, None)])[0]
        candidates.append(
            AlertCandidate(
                alert_key=f"schedule_delay:T{task.task_id}",
                alert_type=AlertType.SCHEDULE_DELAY,
                severity=severity,
                title=f"Schedule delay risk: {task.title}",
                description=f"Task T{task.task_id} shows schedule slippage risk: {'; '.join(reasons)}.",
                task_id=task.task_id,
                task_title=task.title,
                employee_id=primary[0],
                employee_name=primary[1],
            )
        )

    # 7. Stalled tasks (In Progress with no update within threshold)
    latest_activity_by_task: dict[int, datetime] = {}
    for activity in state.activity_history:
        rec = _ensure_utc(activity.recorded_at)
        if rec is None:
            continue
        prev = latest_activity_by_task.get(activity.task_id)
        if prev is None or rec > prev:
            latest_activity_by_task[activity.task_id] = rec

    for task in state.plan.tasks:
        prog = progress_by_id.get(task.task_id)
        if prog is None or prog.status != TaskStatus.IN_PROGRESS:
            continue

        updated_ts = _ensure_utc(prog.updated_at)
        activity_ts = latest_activity_by_task.get(task.task_id)
        timestamps = [ts for ts in (updated_ts, activity_ts) if ts is not None]
        if not timestamps:
            continue

        latest_ts = max(timestamps)
        elapsed_hours = (reference_time - latest_ts).total_seconds() / 3600.0
        if elapsed_hours >= stall_threshold_hours:
            severity = (
                AlertSeverity.HIGH
                if elapsed_hours >= stall_threshold_hours * 2
                else AlertSeverity.MEDIUM
            )
            primary = owners_by_task.get(task.task_id, [(None, None)])[0]
            candidates.append(
                AlertCandidate(
                    alert_key=f"stalled_task:T{task.task_id}",
                    alert_type=AlertType.STALLED_TASK,
                    severity=severity,
                    title=f"Stalled task: {task.title}",
                    description=(
                        f"Task T{task.task_id} has remained In Progress at {prog.progress_percent:.0f}% "
                        f"with no update for {elapsed_hours:.1f} hours "
                        f"(threshold: {stall_threshold_hours:g}h)."
                    ),
                    task_id=task.task_id,
                    task_title=task.title,
                    employee_id=primary[0],
                    employee_name=primary[1],
                )
            )

    return candidates


def reconcile_alerts(
    *,
    existing_alerts: list[ProjectAlert],
    candidates: list[AlertCandidate],
    session_name: str,
    project_id: int | None,
    now: datetime,
) -> list[ProjectAlert]:
    """Synchronize detected candidates with persisted alerts without creating duplicates."""
    detected_by_key = {candidate.alert_key: candidate for candidate in candidates}
    updated_alerts: list[ProjectAlert] = []
    seen_keys: set[str] = set()

    for existing in existing_alerts:
        seen_keys.add(existing.alert_key)
        candidate = detected_by_key.get(existing.alert_key)
        if candidate is not None:
            if existing.status == AlertStatus.RESOLVED:
                # Condition returned -> reopen cleanly
                updated_alerts.append(
                    existing.model_copy(
                        update={
                            "project_id": project_id,
                            "session_name": session_name,
                            "severity": candidate.severity,
                            "title": candidate.title,
                            "description": candidate.description,
                            "task_id": candidate.task_id,
                            "task_title": candidate.task_title,
                            "employee_id": candidate.employee_id,
                            "employee_name": candidate.employee_name,
                            "status": AlertStatus.ACTIVE,
                            "detected_at": now,
                            "last_seen_at": now,
                            "acknowledged_at": None,
                            "resolved_at": None,
                            "occurrence_count": existing.occurrence_count + 1,
                        }
                    )
                )
            else:
                # Active or Acknowledged -> preserve lifecycle status without duplicating
                updated_alerts.append(
                    existing.model_copy(
                        update={
                            "project_id": project_id,
                            "session_name": session_name,
                            "severity": candidate.severity,
                            "title": candidate.title,
                            "description": candidate.description,
                            "task_id": candidate.task_id,
                            "task_title": candidate.task_title,
                            "employee_id": candidate.employee_id,
                            "employee_name": candidate.employee_name,
                            "last_seen_at": now,
                        }
                    )
                )
        else:
            if existing.status in (AlertStatus.ACTIVE, AlertStatus.ACKNOWLEDGED):
                updated_alerts.append(
                    existing.model_copy(
                        update={
                            "status": AlertStatus.RESOLVED,
                            "resolved_at": now,
                        }
                    )
                )
            else:
                updated_alerts.append(existing)

    for candidate in candidates:
        if candidate.alert_key in seen_keys:
            continue
        updated_alerts.append(
            ProjectAlert(
                alert_id=candidate.alert_key,
                alert_key=candidate.alert_key,
                project_id=project_id,
                session_name=session_name,
                alert_type=candidate.alert_type,
                severity=candidate.severity,
                title=candidate.title,
                description=candidate.description,
                task_id=candidate.task_id,
                task_title=candidate.task_title,
                employee_id=candidate.employee_id,
                employee_name=candidate.employee_name,
                status=AlertStatus.ACTIVE,
                detected_at=now,
                last_seen_at=now,
                occurrence_count=1,
            )
        )

    updated_alerts.sort(
        key=lambda a: (
            _status_rank(a.status),
            _severity_rank(a.severity),
            a.alert_key,
        )
    )
    return updated_alerts


def run_project_monitoring(
    *,
    state: ProjectManagementState,
    work_schedule: WorkSchedule,
    employees: list[Employee],
    session_name: str,
    project_id: int | None = None,
    current_week: int | None = None,
    as_of: datetime | None = None,
    stall_threshold_hours: float = DEFAULT_STALL_THRESHOLD_HOURS,
) -> tuple[ProjectManagementState, MonitoringReport]:
    """Run deterministic monitoring and return updated state (alerts only) and MonitoringReport."""
    now = _ensure_utc(as_of) if as_of is not None else datetime.now(timezone.utc)
    if now is None:
        now = datetime.now(timezone.utc)

    candidates = evaluate_monitoring_rules(
        state=state,
        work_schedule=work_schedule,
        employees=employees,
        session_name=session_name,
        current_week=current_week,
        as_of=now,
        stall_threshold_hours=stall_threshold_hours,
    )
    reconciled = reconcile_alerts(
        existing_alerts=state.alerts,
        candidates=candidates,
        session_name=session_name,
        project_id=project_id,
        now=now,
    )
    updated_state = state.model_copy(update={"alerts": reconciled})
    report = MonitoringReport(
        session_name=session_name,
        project_id=project_id,
        evaluated_at=now,
        summary=summarize_alerts(reconciled),
        alerts=reconciled,
    )
    return updated_state, report


def acknowledge_alert(
    state: ProjectManagementState,
    alert_id: str,
    *,
    now: datetime | None = None,
) -> tuple[ProjectManagementState, ProjectAlert]:
    """Mark an active alert as acknowledged without modifying tasks, progress, or schedule."""
    timestamp = _ensure_utc(now) if now is not None else datetime.now(timezone.utc)
    if timestamp is None:
        timestamp = datetime.now(timezone.utc)

    target: ProjectAlert | None = None
    updated_alerts: list[ProjectAlert] = []
    for alert in state.alerts:
        if alert.alert_id == alert_id:
            if alert.status == AlertStatus.RESOLVED:
                raise ValueError(f"Alert '{alert_id}' is already resolved and cannot be acknowledged")
            if alert.status == AlertStatus.ACTIVE:
                target = alert.model_copy(
                    update={
                        "status": AlertStatus.ACKNOWLEDGED,
                        "acknowledged_at": timestamp,
                    }
                )
            else:
                target = alert
            updated_alerts.append(target)
        else:
            updated_alerts.append(alert)

    if target is None:
        raise FileNotFoundError(f"Alert '{alert_id}' not found")

    updated_state = state.model_copy(update={"alerts": updated_alerts})
    return updated_state, target
