import math
from typing import Any

from pydantic import ValidationError

from schemas.final_report import FinalProjectReport
from schemas.project_plan import ProjectPlan
from schemas.task_breakdown import TaskBreakdown

VALID_PRIORITIES = {"high", "medium", "low"}
HOURS_TOLERANCE = 0.01
SUBTASK_HOURS_TOLERANCE = 0.1


class PlanValidationError(ValueError):
    """Raised when an AI-generated project plan fails structural or semantic validation."""

    def __init__(self, errors: list[str] | str):
        if isinstance(errors, str):
            self.errors = [errors]
        else:
            self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def _is_valid_positive_int(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, int) and value > 0


def _is_valid_positive_finite_number(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and value > 0
    )


def _task_label(task_id: Any) -> str:
    if not isinstance(task_id, bool) and isinstance(task_id, int):
        return f"T{task_id}"
    return repr(task_id)


def _extract_field(item: Any, key: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _find_cycle_path(dependencies: dict[int, list[int]]) -> list[int] | None:
    """Return the first dependency cycle path [a, ..., a], or None if acyclic."""
    visited: set[int] = set()
    stack: list[int] = []
    on_stack: set[int] = set()

    def dfs(node: int) -> list[int] | None:
        visited.add(node)
        stack.append(node)
        on_stack.add(node)

        for dep in dependencies.get(node, []):
            if dep not in dependencies:
                continue
            if dep in on_stack:
                idx = stack.index(dep)
                return [*stack[idx:], dep]
            if dep not in visited:
                cycle = dfs(dep)
                if cycle is not None:
                    return cycle

        stack.pop()
        on_stack.remove(node)
        return None

    for task_id in dependencies:
        if task_id not in visited:
            cycle = dfs(task_id)
            if cycle is not None:
                return cycle
    return None


def validate_project_plan(
    plan: ProjectPlan | dict[str, Any],
    task_breakdowns: list[TaskBreakdown | dict[str, Any]] | None = None,
    *,
    require_breakdowns: bool = False,
) -> ProjectPlan:
    """Validate an AI-generated project plan (and optional task breakdowns).

    Raises PlanValidationError with specific, actionable error messages when any
    structural, effort, priority, skill, dependency, or breakdown rule fails.
    Returns a validated ProjectPlan without mutating valid input data.
    """
    if not isinstance(plan, (ProjectPlan, dict)):
        raise PlanValidationError(
            f"Project plan must be a ProjectPlan or dict, got {type(plan).__name__}"
        )

    errors: list[str] = []

    project_name = _extract_field(plan, "project_name")
    if not isinstance(project_name, str) or not project_name.strip():
        errors.append("Project plan is missing a valid project_name")

    project_summary = _extract_field(plan, "project_summary")
    if not isinstance(project_summary, str) or not project_summary.strip():
        errors.append("Project plan is missing a valid project_summary")

    raw_tasks = _extract_field(plan, "tasks")
    if not isinstance(raw_tasks, list) or not raw_tasks:
        errors.append("Project plan must contain at least one task")
        raise PlanValidationError(errors)

    seen_task_ids: set[int] = set()
    valid_task_hours: dict[int, float] = {}
    dep_graph: dict[int, list[int]] = {}
    computed_total_hours = 0.0
    all_hours_valid = True

    for index, task in enumerate(raw_tasks):
        if not isinstance(task, dict) and not hasattr(task, "task_id"):
            errors.append(f"Task at index {index} must be an object/dict")
            all_hours_valid = False
            continue

        task_id = _extract_field(task, "task_id")
        if not _is_valid_positive_int(task_id):
            errors.append(
                f"Task at index {index} has invalid task ID: {task_id!r} "
                "(must be a positive integer)"
            )
            label = f"index {index}"
            task_id_valid = False
        else:
            label = _task_label(task_id)
            task_id_valid = True
            if task_id in seen_task_ids:
                errors.append(f"Duplicate task ID: {label}")
            else:
                seen_task_ids.add(task_id)

        title = _extract_field(task, "title")
        if not isinstance(title, str) or not title.strip():
            errors.append(f"Task {label} is missing a valid title")

        description = _extract_field(task, "description")
        if not isinstance(description, str) or not description.strip():
            errors.append(f"Task {label} is missing a valid description")

        hours = _extract_field(task, "estimated_hours")
        if not _is_valid_positive_finite_number(hours):
            errors.append(
                f"Task {label} has invalid estimated hours: {hours!r} "
                "(must be a finite positive number)"
            )
            all_hours_valid = False
        else:
            computed_total_hours += float(hours)
            if task_id_valid and task_id not in valid_task_hours:
                valid_task_hours[task_id] = float(hours)

        priority = _extract_field(task, "priority")
        if (
            not isinstance(priority, str)
            or not priority.strip()
            or priority.strip().casefold() not in VALID_PRIORITIES
        ):
            errors.append(
                f"Task {label} has an unsupported priority value: {priority!r} "
                "(expected High, Medium, or Low)"
            )

        skills = _extract_field(task, "required_skills")
        if not isinstance(skills, list):
            errors.append(
                f"Task {label} required_skills must be a list of non-empty strings"
            )
        else:
            invalid_skill = any(
                not isinstance(skill, str) or not skill.strip()
                for skill in skills
            )
            if invalid_skill:
                errors.append(
                    f"Task {label} contains empty or non-string required_skills entries"
                )
            elif not skills:
                errors.append(f"Task {label} must have at least one required skill")

        deps = _extract_field(task, "dependencies", [])
        if deps is None:
            deps = []
        if not isinstance(deps, list):
            errors.append(f"Task {label} dependencies must be a list of task IDs")
        else:
            seen_deps: set[int] = set()
            clean_deps: list[int] = []
            for dep in deps:
                if not _is_valid_positive_int(dep):
                    errors.append(
                        f"Task {label} has invalid dependency ID: {dep!r} "
                        "(must be a positive integer)"
                    )
                    continue
                if dep in seen_deps:
                    errors.append(
                        f"Task {label} contains duplicate dependency {_task_label(dep)}"
                    )
                    continue
                seen_deps.add(dep)
                if task_id_valid and dep == task_id:
                    errors.append(f"Task {label} cannot depend on itself")
                    continue
                clean_deps.append(dep)
            if task_id_valid and task_id not in dep_graph:
                dep_graph[task_id] = clean_deps

    # Validate dependency references and cycles across all collected tasks.
    for task_id, deps in dep_graph.items():
        label = _task_label(task_id)
        for dep in deps:
            if dep not in seen_task_ids:
                errors.append(
                    f"Task {label} references unknown dependency {_task_label(dep)}"
                )

    cycle = _find_cycle_path(dep_graph)
    if cycle is not None:
        cycle_str = " -> ".join(_task_label(tid) for tid in cycle)
        errors.append(f"Circular dependency detected: {cycle_str}")

    total_hours = _extract_field(plan, "total_estimated_hours")
    if not _is_valid_positive_finite_number(total_hours):
        errors.append(
            f"Project total_estimated_hours is invalid: {total_hours!r} "
            "(must be a finite positive number)"
        )
    elif all_hours_valid and abs(computed_total_hours - float(total_hours)) > HOURS_TOLERANCE:
        errors.append(
            f"Total estimated hours ({float(total_hours)}) must equal the sum "
            f"of task hours ({round(computed_total_hours, 4)})"
        )

    risks = _extract_field(plan, "risks", [])
    if risks is not None and not isinstance(risks, list):
        errors.append("Project risks must be a list of strings")
    elif isinstance(risks, list) and any(not isinstance(r, str) for r in risks):
        errors.append("Project risks entries must be strings")

    if task_breakdowns is not None:
        _validate_task_breakdowns(
            seen_task_ids=seen_task_ids,
            valid_task_hours=valid_task_hours,
            task_breakdowns=task_breakdowns,
            require_breakdowns=require_breakdowns,
            errors=errors,
        )

    if errors:
        raise PlanValidationError(errors)

    if isinstance(plan, ProjectPlan):
        return plan

    try:
        return ProjectPlan.model_validate(plan)
    except (ValidationError, ValueError) as exc:
        raise PlanValidationError(str(exc)) from exc


def _validate_task_breakdowns(
    *,
    seen_task_ids: set[int],
    valid_task_hours: dict[int, float],
    task_breakdowns: Any,
    require_breakdowns: bool,
    errors: list[str],
) -> None:
    if not isinstance(task_breakdowns, list):
        errors.append("task_breakdowns must be a list")
        return

    if not task_breakdowns:
        if require_breakdowns:
            errors.append("Project report is missing task breakdowns")
        return

    seen_breakdown_task_ids: set[int] = set()

    for idx, bd in enumerate(task_breakdowns):
        bd_task_id = _extract_field(bd, "task_id")
        if not _is_valid_positive_int(bd_task_id):
            errors.append(
                f"Task breakdown at index {idx} has invalid task ID: {bd_task_id!r}"
            )
            continue

        bd_label = _task_label(bd_task_id)
        if bd_task_id not in seen_task_ids:
            errors.append(
                f"Task breakdown references unknown task {bd_label}"
            )
        if bd_task_id in seen_breakdown_task_ids:
            errors.append(f"Duplicate task breakdown for task {bd_label}")
        seen_breakdown_task_ids.add(bd_task_id)

        bd_title = _extract_field(bd, "task_title")
        if not isinstance(bd_title, str) or not bd_title.strip():
            errors.append(f"Task breakdown for {bd_label} is missing task_title")

        parent_hours = _extract_field(bd, "parent_estimated_hours")
        if not _is_valid_positive_finite_number(parent_hours):
            errors.append(
                f"Task breakdown for {bd_label} has invalid parent_estimated_hours: {parent_hours!r}"
            )
        elif bd_task_id in valid_task_hours:
            task_hours = valid_task_hours[bd_task_id]
            if abs(float(parent_hours) - task_hours) > HOURS_TOLERANCE:
                errors.append(
                    f"Task breakdown for {bd_label} parent_estimated_hours "
                    f"({float(parent_hours)}) does not match task estimated_hours ({task_hours})"
                )

        subtasks = _extract_field(bd, "subtasks")
        if not isinstance(subtasks, list) or not subtasks:
            errors.append(
                f"Task breakdown for {bd_label} must contain at least one subtask"
            )
            continue

        seen_subtask_ids: set[int] = set()
        subtask_total = 0.0
        all_subtasks_valid = True

        for s_idx, subtask in enumerate(subtasks):
            sub_id = _extract_field(subtask, "subtask_id")
            if not _is_valid_positive_int(sub_id):
                errors.append(
                    f"Task {bd_label} subtask at index {s_idx} has invalid subtask_id: {sub_id!r}"
                )
            elif sub_id in seen_subtask_ids:
                errors.append(
                    f"Task {bd_label} contains duplicate subtask ID: {sub_id}"
                )
            else:
                seen_subtask_ids.add(sub_id)

            sub_title = _extract_field(subtask, "title")
            if not isinstance(sub_title, str) or not sub_title.strip():
                errors.append(
                    f"Task {bd_label} subtask {sub_id!r} is missing a valid title"
                )

            sub_desc = _extract_field(subtask, "description")
            if not isinstance(sub_desc, str) or not sub_desc.strip():
                errors.append(
                    f"Task {bd_label} subtask {sub_id!r} is missing a valid description"
                )

            sub_hours = _extract_field(subtask, "estimated_hours")
            if not _is_valid_positive_finite_number(sub_hours):
                errors.append(
                    f"Task {bd_label} subtask {sub_id!r} has invalid estimated hours: {sub_hours!r}"
                )
                all_subtasks_valid = False
            else:
                subtask_total += float(sub_hours)

        if all_subtasks_valid and _is_valid_positive_finite_number(parent_hours):
            if abs(subtask_total - float(parent_hours)) > SUBTASK_HOURS_TOLERANCE:
                errors.append(
                    f"Task {bd_label} subtask hours total ({round(subtask_total, 4)}) "
                    f"must match parent task hours ({float(parent_hours)})"
                )

    for planned_id in sorted(seen_task_ids):
        if planned_id not in seen_breakdown_task_ids:
            errors.append(
                f"Missing task breakdown for task {_task_label(planned_id)}"
            )


def validate_final_report(
    report: FinalProjectReport,
    *,
    require_breakdowns: bool = False,
) -> FinalProjectReport:
    """Validate the project_plan and task_breakdowns inside a FinalProjectReport."""
    if not isinstance(report, FinalProjectReport):
        raise PlanValidationError(
            f"Expected FinalProjectReport, got {type(report).__name__}"
        )
    validate_project_plan(
        report.project_plan,
        task_breakdowns=report.task_breakdowns,
        require_breakdowns=require_breakdowns,
    )
    return report
