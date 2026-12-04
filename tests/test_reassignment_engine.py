
import pytest

from schemas.assignment import TaskAssignment
from schemas.employee import Employee, EmployeeRoster
from schemas.project_management import (
    ProjectManagementState,
    TaskProgress,
)
from schemas.project_plan import ProjectPlan
from utils.reassignment_engine import reassign_task


@pytest.fixture
def setup_data():
    plan = ProjectPlan(
        project_name="Demo",
        project_summary="Test project",
        total_estimated_hours=5,
        tasks=[
            {
                "task_id": 1,
                "title": "Build API",
                "description": "Implement API",
                "required_skills": ["Python"],
                "estimated_hours": 5,
                "priority": "High",
                "dependencies": [],
            }
        ],
    )

    roster = EmployeeRoster(
        employees=[
            {
                "employee_id": "E1",
                "employee_name": "Alice",
                "role": "Backend Developer",
                "skills": ["Python"],
                "experience": 3,
                "current_workload_percent": 20,
                "weekly_capacity_hours": 40,
            },
            {
                "employee_id": "E2",
                "employee_name": "Bob",
                "role": "Backend Developer",
                "skills": ["Python"],
                "experience": 4,
                "current_workload_percent": 30,
                "weekly_capacity_hours": 40,
            },
        ]
    )

    state = ProjectManagementState(
        plan=plan,
        task_progress=[TaskProgress(task_id=1)],
        assignments=[
            TaskAssignment(
                task_id=1,
                task_title="Build API",
                employee_id="E1",
                employee_name="Alice",
                match_score=0.9,
                assignment_reason="Best skill match",
            )
        ],
    )

    return state, roster


def test_successful_reassignment(setup_data):
    state, roster = setup_data

    updated = reassign_task(
        state,
        roster,
        task_id=1,
        new_employee_id="E2",
        reason="Alice is unavailable",
    )

    assignment = updated.assignments[0]

    assert assignment.employee_id == "E2"
    assert assignment.employee_name == "Bob"
    assert assignment.assignment_reason == "Reassigned: Alice is unavailable"


def test_reassignment_history_is_recorded(setup_data):
    state, roster = setup_data

    updated = reassign_task(
        state,
        roster,
        task_id=1,
        new_employee_id="E2",
        reason="Workload balancing",
    )

    change = updated.assignment_changes[0]

    assert change.task_id == 1
    assert change.previous_employee_id == "E1"
    assert change.new_employee_id == "E2"
    assert change.reason == "Workload balancing"


def test_original_state_is_unchanged(setup_data):
    state, roster = setup_data

    reassign_task(
        state,
        roster,
        task_id=1,
        new_employee_id="E2",
        reason="Rebalance workload",
    )

    assert state.assignments[0].employee_id == "E1"
    assert state.assignment_changes == []


def test_unknown_employee_is_rejected(setup_data):
    state, roster = setup_data

    with pytest.raises(ValueError, match="Unknown employee ID"):
        reassign_task(
            state,
            roster,
            task_id=1,
            new_employee_id="E999",
            reason="Reassignment test",
        )


def test_unknown_task_is_rejected(setup_data):
    state, roster = setup_data

    with pytest.raises(ValueError, match="Unknown task ID"):
        reassign_task(
            state,
            roster,
            task_id=999,
            new_employee_id="E2",
            reason="Reassignment test",
        )


def test_same_employee_reassignment_is_rejected(setup_data):
    state, roster = setup_data

    with pytest.raises(ValueError, match="already assigned"):
        reassign_task(
            state,
            roster,
            task_id=1,
            new_employee_id="E1",
            reason="Reassignment test",
        )

def test_reassignment_rejects_missing_skills(setup_data):
    state, roster = setup_data

    with pytest.raises(ValueError, match="lacks required skills"):
        reassign_task(
            state,
            roster,
            task_id=1,
            new_employee_id="E2",
            reason="Test missing skills",
        ) if False else reassign_task(
            state,
            EmployeeRoster(
                employees=[
                    Employee(
                        employee_id="E3",
                        employee_name="Charlie",
                        role="Designer",
                        skills=["Figma"],
                        experience=2,
                        current_workload_percent=10,
                        weekly_capacity_hours=40,
                    ),
                    *roster.employees,
                ]
            ),
            task_id=1,
            new_employee_id="E3",
            reason="Test missing skills",
        )


def test_reassignment_rejects_insufficient_capacity(setup_data):
    state, roster = setup_data

    limited_roster = EmployeeRoster(
        employees=[
            roster.employees[0],
            Employee(
                employee_id="E3",
                employee_name="Charlie",
                role="Backend Developer",
                skills=["Python"],
                experience=3,
                current_workload_percent=95,
                weekly_capacity_hours=40,
            ),
        ]
    )

    with pytest.raises(ValueError, match="Insufficient weekly capacity"):
        reassign_task(
            state,
            limited_roster,
            task_id=1,
            new_employee_id="E3",
            reason="Test insufficient capacity",
        )


def test_reassignment_rejects_blank_reason(setup_data):
    state, roster = setup_data

    with pytest.raises(ValueError, match="reason"):
        reassign_task(
            state,
            roster,
            task_id=1,
            new_employee_id="E2",
            reason="  ",
        )


def test_multi_week_reassignment_succeeds_with_work_schedule():
    from schemas.work_schedule import ScheduledTask, WeeklyAllocation, WorkSchedule
    from utils.work_scheduler import schedule_and_assign_tasks

    plan = ProjectPlan(
        project_name="MultiWeekDemo",
        project_summary="Multi-week task reassignment",
        total_estimated_hours=55,
        tasks=[
            {
                "task_id": 1,
                "title": "Build Core Engine",
                "description": "Large task spanning two weeks",
                "required_skills": ["Python"],
                "estimated_hours": 55,
                "priority": "High",
                "dependencies": [],
            }
        ],
    )
    roster = EmployeeRoster(
        employees=[
            Employee(
                employee_id="E1",
                employee_name="Alice",
                role="Backend Developer",
                skills=["Python"],
                experience=4,
                current_workload_percent=25,
                weekly_capacity_hours=40,
            ),
            Employee(
                employee_id="E2",
                employee_name="Bob",
                role="Backend Developer",
                skills=["Python"],
                experience=3,
                current_workload_percent=25,  # 30h in Week 1, 40h in Week 2
                weekly_capacity_hours=40,
            ),
        ]
    )

    schedule, report = schedule_and_assign_tasks(plan, roster.employees)
    assert len(schedule.scheduled_tasks) == 1
    assert schedule.scheduled_tasks[0].employee_id == "E1"
    assert schedule.scheduled_tasks[0].start_week == 1
    assert schedule.scheduled_tasks[0].completion_week == 2

    state = ProjectManagementState(
        plan=plan,
        task_progress=[TaskProgress(task_id=1)],
        assignments=report.assignments,
    )

    # Without work_schedule, 55h > 30h single-week capacity is rejected (legacy fallback).
    with pytest.raises(ValueError, match="Insufficient weekly capacity"):
        reassign_task(
            state,
            roster,
            task_id=1,
            new_employee_id="E2",
            reason="Legacy call without schedule",
        )

    # With work_schedule, 30h (Week 1) + 25h (Week 2) fits Bob's capacity.
    updated = reassign_task(
        state,
        roster,
        task_id=1,
        new_employee_id="E2",
        reason="Move multi-week work to Bob",
        work_schedule=schedule,
    )

    assert updated.assignments[0].employee_id == "E2"
    assert updated.assignments[0].employee_name == "Bob"
    assert updated.assignment_changes[-1].previous_employee_id == "E1"
    assert updated.assignment_changes[-1].new_employee_id == "E2"


def test_multi_week_reassignment_rejects_insufficient_capacity_in_required_week():
    from schemas.work_schedule import ScheduledTask, WeeklyAllocation, WorkSchedule

    plan = ProjectPlan(
        project_name="Week2Conflict",
        project_summary="Week 2 conflict test",
        total_estimated_hours=70,
        tasks=[
            {
                "task_id": 1,
                "title": "Long Feature",
                "description": "Needs 25h in Week 1 and 30h in Week 2",
                "required_skills": ["Python"],
                "estimated_hours": 55,
                "priority": "High",
                "dependencies": [],
            },
            {
                "task_id": 2,
                "title": "Existing Bob Task",
                "description": "Consumes 15h of Bob's Week 2 capacity",
                "required_skills": ["Python"],
                "estimated_hours": 15,
                "priority": "Medium",
                "dependencies": [],
            },
        ],
    )
    roster = EmployeeRoster(
        employees=[
            Employee(
                employee_id="E1",
                employee_name="Alice",
                role="Developer",
                skills=["Python"],
                experience=4,
                current_workload_percent=0,
                weekly_capacity_hours=40,
            ),
            Employee(
                employee_id="E2",
                employee_name="Bob",
                role="Developer",
                skills=["Python"],
                experience=4,
                current_workload_percent=0,
                weekly_capacity_hours=40,
            ),
        ]
    )
    state = ProjectManagementState(
        plan=plan,
        task_progress=[TaskProgress(task_id=1), TaskProgress(task_id=2)],
        assignments=[
            TaskAssignment(
                task_id=1,
                task_title="Long Feature",
                employee_id="E1",
                employee_name="Alice",
                match_score=0.9,
                assignment_reason="Initial",
            ),
            TaskAssignment(
                task_id=2,
                task_title="Existing Bob Task",
                employee_id="E2",
                employee_name="Bob",
                match_score=0.9,
                assignment_reason="Initial",
            ),
        ],
    )
    schedule = WorkSchedule(
        scheduled_tasks=[
            ScheduledTask(
                task_id=1,
                task_title="Long Feature",
                employee_id="E1",
                employee_name="Alice",
                total_estimated_hours=55,
                weekly_allocations=[
                    WeeklyAllocation(week=1, allocated_hours=25),
                    WeeklyAllocation(week=2, allocated_hours=30),
                ],
                start_week=1,
                completion_week=2,
                assignment_reason="Initial",
            ),
            ScheduledTask(
                task_id=2,
                task_title="Existing Bob Task",
                employee_id="E2",
                employee_name="Bob",
                total_estimated_hours=15,
                weekly_allocations=[WeeklyAllocation(week=2, allocated_hours=15)],
                start_week=2,
                completion_week=2,
                assignment_reason="Initial",
            ),
        ]
    )

    with pytest.raises(ValueError, match="insufficient capacity in week 2"):
        reassign_task(
            state,
            roster,
            task_id=1,
            new_employee_id="E2",
            reason="Should fail due to Week 2 conflict",
            work_schedule=schedule,
        )


def test_unscheduled_task_keeps_legacy_single_week_fallback():
    from schemas.work_schedule import WorkSchedule

    plan = ProjectPlan(
        project_name="UnscheduledFallback",
        project_summary="Unscheduled task keeps legacy fallback check",
        total_estimated_hours=50,
        tasks=[
            {
                "task_id": 1,
                "title": "Unscheduled Large Task",
                "description": "Not in schedule",
                "required_skills": ["Python"],
                "estimated_hours": 50,
                "priority": "High",
                "dependencies": [],
            }
        ],
    )
    roster = EmployeeRoster(
        employees=[
            Employee(
                employee_id="E1",
                employee_name="Alice",
                role="Developer",
                skills=["Python"],
                experience=3,
                current_workload_percent=0,
                weekly_capacity_hours=40,
            ),
            Employee(
                employee_id="E2",
                employee_name="Bob",
                role="Developer",
                skills=["Python"],
                experience=3,
                current_workload_percent=0,
                weekly_capacity_hours=40,
            ),
        ]
    )
    state = ProjectManagementState(
        plan=plan,
        task_progress=[TaskProgress(task_id=1)],
        assignments=[
            TaskAssignment(
                task_id=1,
                task_title="Unscheduled Large Task",
                employee_id="E1",
                employee_name="Alice",
                match_score=0.9,
                assignment_reason="Manual",
            )
        ],
    )
    empty_schedule = WorkSchedule(scheduled_tasks=[], unscheduled_tasks=[{"task_id": 1, "reason": "Unscheduled"}])

    with pytest.raises(ValueError, match="Insufficient weekly capacity"):
        reassign_task(
            state,
            roster,
            task_id=1,
            new_employee_id="E2",
            reason="Should apply legacy check for unscheduled task",
            work_schedule=empty_schedule,
        )
