
from pathlib import Path

from api.services import create_management_session
from api.sqlite_store import SqliteStore
from schemas.employee import Employee
from schemas.final_report import FinalProjectReport
from schemas.project_plan import ProjectPlan
from utils.work_scheduler import (
    build_work_schedule,
    derive_assignments_from_schedule,
    schedule_and_assign_tasks,
)


def make_employee(
    employee_id: str = "EMP001",
    name: str = "Rahul",
    skills: list[str] | None = None,
    experience: float = 3,
    workload: float = 40,
    capacity: float = 40,
) -> Employee:
    return Employee(
        employee_id=employee_id,
        employee_name=name,
        role="Developer",
        skills=skills or ["Python", "FastAPI"],
        experience=experience,
        current_workload_percent=workload,
        weekly_capacity_hours=capacity,
    )


def test_task_spans_multiple_weeks():
    employee = make_employee(
        skills=["Python", "FastAPI", "API Design"],
        workload=40,
        capacity=40,
    )

    plan = ProjectPlan.model_validate({
        "project_name": "Test Project",
        "project_summary": "Multi-week scheduling test",
        "total_estimated_hours": 30,
        "tasks": [{
            "task_id": 1,
            "title": "Build backend",
            "description": "Implement core endpoints",
            "required_skills": ["Python", "FastAPI", "API Design"],
            "estimated_hours": 30,
            "priority": "High",
            "dependencies": [],
        }],
    })

    schedule = build_work_schedule(plan, [employee])

    assert len(schedule.scheduled_tasks) == 1
    task = schedule.scheduled_tasks[0]

    assert task.total_estimated_hours == 30
    assert sum(
        allocation.allocated_hours
        for allocation in task.weekly_allocations
    ) == 30
    assert task.start_week == 1
    assert task.completion_week == 2
    assert task.weekly_allocations[0].allocated_hours == 24
    assert task.weekly_allocations[1].allocated_hours == 6


def test_skill_aliases_and_candidate_scoring():
    # EMP001 matches 100% via aliases ("Py", "Postgres") and has lower workload.
    alice = make_employee(
        employee_id="EMP001",
        name="Alice",
        skills=["Py", "Postgres"],
        experience=5,
        workload=10,
    )
    # EMP002 matches only 50% ("Python").
    bob = make_employee(
        employee_id="EMP002",
        name="Bob",
        skills=["Python"],
        experience=5,
        workload=0,
    )
    # EMP003 has < 50% skill match (0%) -> ineligible.
    charlie = make_employee(
        employee_id="EMP003",
        name="Charlie",
        skills=["Figma"],
        experience=7,
        workload=0,
    )

    plan = ProjectPlan.model_validate({
        "project_name": "Alias Test",
        "project_summary": "Verify alias matching and ranking",
        "total_estimated_hours": 10,
        "tasks": [{
            "task_id": 1,
            "title": "Database API",
            "description": "Build DB layer",
            "required_skills": ["Python", "PostgreSQL"],
            "estimated_hours": 10,
            "priority": "High",
            "dependencies": [],
        }],
    })

    schedule, report = schedule_and_assign_tasks(plan, [charlie, bob, alice])

    assert len(schedule.scheduled_tasks) == 1
    assert len(report.assignments) == 1
    assert schedule.scheduled_tasks[0].employee_id == "EMP001"
    assert report.assignments[0].employee_id == "EMP001"
    assert "python" in schedule.scheduled_tasks[0].assignment_reason
    assert "postgresql" in schedule.scheduled_tasks[0].assignment_reason
    assert "100%" in schedule.scheduled_tasks[0].assignment_reason
    assert report.assignments[0].match_score > 0.8


def test_dependency_aware_and_capacity_aware_scheduling():
    dev = make_employee(
        employee_id="EMP001",
        name="Dev",
        skills=["Python", "SQL"],
        workload=50,
        capacity=40,
    )
    plan = ProjectPlan.model_validate({
        "project_name": "Dependency Test",
        "project_summary": "Dependent task starts after prerequisite completion",
        "total_estimated_hours": 40,
        "tasks": [
            {
                "task_id": 2,
                "title": "API endpoints",
                "description": "Depends on schema",
                "required_skills": ["Python"],
                "estimated_hours": 10,
                "priority": "High",
                "dependencies": [1],
            },
            {
                "task_id": 1,
                "title": "Schema",
                "description": "Initial DB schema",
                "required_skills": ["SQL"],
                "estimated_hours": 30,
                "priority": "Medium",
                "dependencies": [],
            },
        ],
    })

    schedule, report = schedule_and_assign_tasks(plan, [dev])
    by_id = {item.task_id: item for item in schedule.scheduled_tasks}

    # Task 1 needs 30h; week 1 has 20h available, so it completes in week 2.
    assert by_id[1].start_week == 1
    assert by_id[1].completion_week == 2
    assert [a.allocated_hours for a in by_id[1].weekly_allocations] == [20, 10]

    # Task 2 depends on Task 1 -> cannot start before week 3.
    assert by_id[2].start_week == 3
    assert by_id[2].completion_week == 3

    # Assignment report matches WorkSchedule task owners 1:1.
    assert {a.task_id: a.employee_id for a in report.assignments} == {
        t.task_id: t.employee_id for t in schedule.scheduled_tasks
    }


def test_unscheduled_tasks_propagate_to_derived_assignments():
    designer = make_employee(employee_id="EMP001", name="Dana", skills=["Figma"])
    plan = ProjectPlan.model_validate({
        "project_name": "Unmatched Skills",
        "project_summary": "No backend developer available",
        "total_estimated_hours": 18,
        "tasks": [
            {
                "task_id": 1,
                "title": "Build backend",
                "description": "Requires Python & FastAPI",
                "required_skills": ["Python", "FastAPI"],
                "estimated_hours": 10,
                "priority": "High",
                "dependencies": [],
            },
            {
                "task_id": 2,
                "title": "Design UI",
                "description": "Requires Figma",
                "required_skills": ["Figma"],
                "estimated_hours": 8,
                "priority": "Medium",
                "dependencies": [],
            },
        ],
    })

    schedule = build_work_schedule(plan, [designer])
    report = derive_assignments_from_schedule(plan, [designer], schedule)

    assert [t.task_id for t in schedule.scheduled_tasks] == [2]
    assert [a.task_id for a in report.assignments] == [2]
    assert [u["task_id"] for u in schedule.unscheduled_tasks] == [1]
    assert [u.task_id for u in report.unassigned_tasks] == [1]


def test_session_initialization_consistency_with_project_team_members(tmp_path: Path):
    """Ensure create_management_session derives assignments strictly from WorkSchedule,
    including multi-week tasks and project-scoped team members (TM{id})."""
    store = SqliteStore(tmp_path / "phase1_consistency.db")
    store.initialize()

    plan = ProjectPlan.model_validate({
        "project_name": "Unified Phase 1 Project",
        "project_summary": "Verify session initialization consistency",
        "total_estimated_hours": 66,
        "tasks": [
            {
                "task_id": 1,
                "title": "Core Backend Service",
                "description": "Multi-week task exceeding single-week capacity",
                "required_skills": ["Python", "FastAPI"],
                "estimated_hours": 50,
                "priority": "High",
                "dependencies": [],
            },
            {
                "task_id": 2,
                "title": "API Integration Tests",
                "description": "Depends on backend service",
                "required_skills": ["Python", "Pytest"],
                "estimated_hours": 16,
                "priority": "Medium",
                "dependencies": [1],
            },
        ],
    })

    from schemas.task_breakdown import Subtask, TaskBreakdown

    base_report = FinalProjectReport.model_validate_json(
        Path("final_report.json").read_text(encoding="utf-8")
    )
    breakdowns = [
        TaskBreakdown(
            task_id=1,
            task_title="Core Backend Service",
            parent_estimated_hours=50,
            subtasks=[
                Subtask(
                    subtask_id=1,
                    title="API Core",
                    description="Build core service",
                    estimated_hours=50,
                )
            ],
        ),
        TaskBreakdown(
            task_id=2,
            task_title="API Integration Tests",
            parent_estimated_hours=16,
            subtasks=[
                Subtask(
                    subtask_id=1,
                    title="Test Suite",
                    description="Run integration tests",
                    estimated_hours=16,
                )
            ],
        ),
    ]
    final_report = base_report.model_copy(
        update={"project_plan": plan, "task_breakdowns": breakdowns}
    )

    project = store.save_project(
        name=plan.project_name,
        summary=plan.project_summary,
        description="Test project",
        final_report=final_report,
    )
    member = store.add_team_member(
        project.id,
        name="Priya Nair",
        role="Backend Lead",
        member_type="employee",
        skills=["Python", "FastAPI", "Pytest"],
        allocation_days=30,
    )

    session = create_management_session(
        store,
        "phase1-unified",
        final_report,
        project_id=project.id,
    )

    scheduled_owners = {
        item.task_id: (item.employee_id, item.employee_name)
        for item in session.work_schedule.scheduled_tasks
    }
    assignment_owners = {
        item.task_id: (item.employee_id, item.employee_name)
        for item in session.management_state.assignments
    }

    assert scheduled_owners == assignment_owners
    assert scheduled_owners[1] == (f"TM{member['id']}", "Priya Nair")
    assert scheduled_owners[2] == (f"TM{member['id']}", "Priya Nair")

    # Task 1 must span multiple weeks (> 40h), and Task 2 must start after Task 1 finishes.
    by_id = {item.task_id: item for item in session.work_schedule.scheduled_tasks}
    assert by_id[1].start_week == 1
    assert by_id[1].completion_week == 2
    assert by_id[2].start_week == 3
    # Derived match_score must use candidate scoring formula rather than hardcoded 1.0 fallback.
    for assignment in session.management_state.assignments:
        assert 0.5 < assignment.match_score < 1.0
