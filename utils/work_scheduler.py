
from schemas.assignment import (
    AssignmentReport,
    TaskAssignment,
    UnassignedTask,
)
from schemas.employee import Employee
from schemas.project_plan import ProjectPlan, Task
from schemas.work_schedule import (
    ScheduledTask,
    WeeklyAllocation,
    WorkSchedule,
)
from utils.skill_matcher import check_skill_match_details

MIN_SKILL_MATCH = 0.5


def compute_candidate_score(skill_match: float, employee: Employee) -> float:
    """Compute candidate ranking score from skill match, workload, and experience."""
    return (
        0.65 * skill_match
        + 0.25 * (1 - employee.current_workload_percent / 100)
        + 0.10 * min(employee.experience, 7) / 35
    )


def _allocate_task_hours(
    task: Task,
    employee: Employee,
    start_week: int,
    remaining_capacity: dict[str, dict[int, float]],
) -> list[WeeklyAllocation]:
    """Simulate multi-week capacity allocation for a task without mutating capacity."""
    week = start_week
    hours_left = task.estimated_hours
    allocations: list[WeeklyAllocation] = []
    emp_capacity = remaining_capacity[employee.employee_id]

    while hours_left > 0:
        if week not in emp_capacity:
            emp_capacity[week] = employee.weekly_capacity_hours

        available = emp_capacity[week]

        if available > 0:
            allocated = round(min(hours_left, available), 2)

            if allocated > 0:
                allocations.append(
                    WeeklyAllocation(
                        week=week,
                        allocated_hours=allocated,
                    )
                )
                hours_left = round(hours_left - allocated, 2)

        if hours_left > 0:
            week += 1

    return allocations if (allocations and hours_left == 0) else []


def build_work_schedule(
    plan: ProjectPlan,
    employees: list[Employee],
) -> WorkSchedule:
    """Authoritatively select assignees and build a dependency- and capacity-aware multi-week schedule."""
    schedule = WorkSchedule()

    # Week 1 accounts for existing workload.
    remaining_capacity = {
        employee.employee_id: {
            1: round(
                employee.weekly_capacity_hours
                * (1 - employee.current_workload_percent / 100),
                2,
            )
        }
        for employee in employees
    }

    scheduled_by_task: dict[int, ScheduledTask] = {}
    pending_tasks = list(plan.tasks)

    while pending_tasks:
        ready_tasks = [
            task
            for task in pending_tasks
            if all(
                dependency_id in scheduled_by_task
                for dependency_id in task.dependencies
            )
        ]

        if not ready_tasks:
            for task in pending_tasks:
                blocked = [
                    dependency_id
                    for dependency_id in task.dependencies
                    if dependency_id not in scheduled_by_task
                ]
                schedule.unscheduled_tasks.append({
                    "task_id": task.task_id,
                    "task_title": task.title,
                    "reason": (
                        f"Blocked by unscheduled prerequisite(s): {blocked}."
                    ),
                })
            break

        ready_tasks.sort(
            key=lambda task: (
                (task.priority or "").strip().casefold() == "high",
                len(task.dependencies),
            ),
            reverse=True,
        )

        for task in ready_tasks:
            candidates = []
            best_match = 0.0

            for employee in employees:
                qualifies, skill_match, matched, required = check_skill_match_details(
                    candidate_skills=employee.skills,
                    task_required_skills=task.required_skills,
                    threshold=MIN_SKILL_MATCH,
                )
                if skill_match > best_match:
                    best_match = skill_match
                if not qualifies:
                    continue

                score = compute_candidate_score(skill_match, employee)
                candidates.append((score, skill_match, matched, required, employee))

            candidates.sort(
                key=lambda item: item[0],
                reverse=True,
            )

            dependency_completion = max(
                (
                    scheduled_by_task[dep].completion_week
                    for dep in task.dependencies
                ),
                default=1,
            )
            earliest_start_week = (
                dependency_completion + 1
                if task.dependencies
                else 1
            )

            selected = None

            for score, skill_match, matched, required, employee in candidates:
                allocations = _allocate_task_hours(
                    task=task,
                    employee=employee,
                    start_week=earliest_start_week,
                    remaining_capacity=remaining_capacity,
                )
                if allocations:
                    selected = (
                        score,
                        skill_match,
                        matched,
                        required,
                        employee,
                        allocations,
                    )
                    break

            if selected is None:
                if not employees or best_match < MIN_SKILL_MATCH:
                    reason = (
                        "No employee meets the minimum skill-match "
                        f"threshold of {MIN_SKILL_MATCH:.0%}. Best available match: "
                        f"{best_match:.0%}."
                    )
                else:
                    reason = (
                        "Employees meet the skill threshold, but "
                        "none has sufficient schedulable weekly capacity."
                    )

                schedule.unscheduled_tasks.append({
                    "task_id": task.task_id,
                    "task_title": task.title,
                    "reason": reason,
                })
                pending_tasks.remove(task)
                continue

            score, skill_match, matched, required, employee, allocations = selected

            # Commit the allocation only after the whole task fits.
            for allocation in allocations:
                remaining_capacity[employee.employee_id][
                    allocation.week
                ] = round(
                    remaining_capacity[employee.employee_id][
                        allocation.week
                    ] - allocation.allocated_hours,
                    2,
                )

            missing = sorted(set(required) - set(matched))

            scheduled = ScheduledTask(
                task_id=task.task_id,
                task_title=task.title,
                employee_id=employee.employee_id,
                employee_name=employee.employee_name,
                total_estimated_hours=task.estimated_hours,
                weekly_allocations=allocations,
                start_week=allocations[0].week,
                completion_week=allocations[-1].week,
                assignment_reason=(
                    f"Matched skills: {', '.join(matched) or 'None'}. "
                    f"Missing skills: {', '.join(missing) or 'None'}. "
                    f"Skill match: {skill_match:.0%}. "
                    f"Scheduled over {len(allocations)} week(s)."
                ),
            )

            schedule.scheduled_tasks.append(scheduled)
            scheduled_by_task[task.task_id] = scheduled
            pending_tasks.remove(task)

    return schedule


def derive_assignments_from_schedule(
    plan: ProjectPlan,
    employees: list[Employee],
    schedule: WorkSchedule,
) -> AssignmentReport:
    """Derive an AssignmentReport directly from the authoritative WorkSchedule."""
    tasks_by_id = {task.task_id: task for task in plan.tasks}
    employees_by_id = {emp.employee_id: emp for emp in employees}

    report = AssignmentReport()
    seen_pairs: set[tuple[int, str]] = set()

    for scheduled in schedule.scheduled_tasks:
        pair = (scheduled.task_id, scheduled.employee_id)
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)

        task = tasks_by_id.get(scheduled.task_id)
        employee = employees_by_id.get(scheduled.employee_id)
        if task is not None and employee is not None:
            _, skill_match, _, _ = check_skill_match_details(
                candidate_skills=employee.skills,
                task_required_skills=task.required_skills,
                threshold=MIN_SKILL_MATCH,
            )
            raw_score = compute_candidate_score(skill_match, employee)
            match_score = round(min(1.0, max(0.0, raw_score)), 3)
        else:
            match_score = 1.0

        report.assignments.append(
            TaskAssignment(
                task_id=scheduled.task_id,
                task_title=scheduled.task_title,
                employee_id=scheduled.employee_id,
                employee_name=scheduled.employee_name,
                match_score=match_score,
                assignment_reason=scheduled.assignment_reason,
            )
        )

    for item in schedule.unscheduled_tasks:
        task_id = item["task_id"]
        task = tasks_by_id.get(task_id)
        title = item.get("task_title") or (task.title if task else f"Task {task_id}")
        report.unassigned_tasks.append(
            UnassignedTask(
                task_id=task_id,
                task_title=title,
                reason=item["reason"],
            )
        )

    return report


def schedule_and_assign_tasks(
    plan: ProjectPlan,
    employees: list[Employee],
) -> tuple[WorkSchedule, AssignmentReport]:
    """Run the authoritative work scheduler and derive matching assignments."""
    schedule = build_work_schedule(plan=plan, employees=employees)
    report = derive_assignments_from_schedule(
        plan=plan,
        employees=employees,
        schedule=schedule,
    )
    return schedule, report
