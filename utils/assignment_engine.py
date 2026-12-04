
from schemas.assignment import AssignmentReport
from schemas.employee import Employee
from schemas.project_plan import ProjectPlan
from utils.work_scheduler import schedule_and_assign_tasks


def assign_tasks(
    plan: ProjectPlan,
    employees: list[Employee],
) -> AssignmentReport:
    """Assign tasks using the authoritative operational work scheduler."""
    _, report = schedule_and_assign_tasks(plan=plan, employees=employees)
    return report
