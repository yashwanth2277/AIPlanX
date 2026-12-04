
import json
from pathlib import Path

from schemas.final_report import FinalProjectReport
from utils.employee_parser import parse_employee_csv
from utils.work_scheduler import schedule_and_assign_tasks


def main():
    report_path = Path("final_report.json")
    employee_path = Path("employees.csv")
    output_path = Path("assignment_report.json")

    if not report_path.is_file():
        print("Error: final_report.json not found.")
        return

    if not employee_path.is_file():
        print("Error: employees.csv not found.")
        return

    try:
        report_data = json.loads(
            report_path.read_text(encoding="utf-8")
        )
        report = FinalProjectReport.model_validate(report_data)
        roster = parse_employee_csv(employee_path)

        plan = report.project_plan
        employees = roster.employees

        # The multi-week scheduler is the authoritative source of truth.
        schedule, assignment_report = schedule_and_assign_tasks(plan, employees)

        result = {
            "project_name": plan.project_name,
            "assignments": [
                item.model_dump()
                for item in assignment_report.assignments
            ],
            "unassigned_tasks": [
                item.model_dump()
                for item in assignment_report.unassigned_tasks
            ],
            "work_schedule": schedule.model_dump(),
        }

        output_path.write_text(
            json.dumps(result, indent=2),
            encoding="utf-8",
        )

        print("\n========== AIPlanX WORKFORCE ALLOCATION ==========")
        print(f"Project: {plan.project_name}")
        print(f"Employees loaded: {len(employees)}")
        print(f"Tasks assigned: {len(assignment_report.assignments)}")
        print(
            f"Tasks unassigned: "
            f"{len(assignment_report.unassigned_tasks)}"
        )
        print(f"Tasks scheduled: {len(schedule.scheduled_tasks)}")
        print(f"Tasks unscheduled: {len(schedule.unscheduled_tasks)}")
        print(f"Report saved to: {output_path.resolve()}")

        print("\nWeekly schedule:")
        for task in schedule.scheduled_tasks:
            print(
                f"- Task {task.task_id}: {task.task_title} "
                f"-> {task.employee_name} "
                f"(Weeks {task.start_week}-{task.completion_week})"
            )

        if schedule.unscheduled_tasks:
            print("\nUnscheduled tasks:")
            for task in schedule.unscheduled_tasks:
                print(
                    f"- Task {task['task_id']}: {task['reason']}"
                )

        # Verify both report sections describe the same tasks.
        assigned_ids = {
            item.task_id
            for item in assignment_report.assignments
        }
        scheduled_ids = {
            item.task_id
            for item in schedule.scheduled_tasks
        }
        assert assigned_ids == scheduled_ids

    except (OSError, ValueError, KeyError) as error:
        print(f"\nAllocation failed: {error}")


if __name__ == "__main__":
    main()
