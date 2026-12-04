from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.main import create_app
from api.sqlite_store import SqliteStore
from schemas.assignment import TaskAssignment
from schemas.project_management import (
    ProjectManagementState,
    TaskProgress,
    TaskStatus,
)
from schemas.project_plan import ProjectPlan, Task
from schemas.work_schedule import ScheduledTask, WeeklyAllocation, WorkSchedule
from utils.management_report_generator import generate_management_report
from utils.project_management_engine import (
    calculate_project_progress,
    update_task_progress,
)


def _make_state() -> ProjectManagementState:
    plan = ProjectPlan(
        project_name="Progress Demo",
        project_summary="Weighted progress test project",
        total_estimated_hours=20,
        tasks=[
            Task(
                task_id=1,
                title="Small Task",
                description="Takes 2 hours",
                required_skills=["Python"],
                estimated_hours=2,
                priority="High",
                dependencies=[],
            ),
            Task(
                task_id=2,
                title="Large Task",
                description="Takes 18 hours",
                required_skills=["Python", "FastAPI"],
                estimated_hours=18,
                priority="High",
                dependencies=[],
            ),
        ],
    )
    return ProjectManagementState(
        plan=plan,
        task_progress=[TaskProgress(task_id=1), TaskProgress(task_id=2)],
        assignments=[
            TaskAssignment(
                task_id=1,
                task_title="Small Task",
                employee_id="EMP001",
                employee_name="Alice",
                match_score=0.9,
                assignment_reason="Skill match",
            ),
            TaskAssignment(
                task_id=2,
                task_title="Large Task",
                employee_id="EMP002",
                employee_name="Bob",
                match_score=0.9,
                assignment_reason="Skill match",
            ),
        ],
    )


# ---------------------------------------------------------------------------
# 1. Task status transitions & validation
# ---------------------------------------------------------------------------

def test_valid_status_transitions_and_history():
    state = _make_state()

    s1 = update_task_progress(
        state,
        task_id=1,
        status=TaskStatus.IN_PROGRESS,
        progress_percent=50,
        actual_hours_spent=1.5,
        comment="Implemented initial module",
        updated_by="Alice",
    )
    s2 = update_task_progress(
        s1,
        task_id=1,
        status=TaskStatus.BLOCKED,
        progress_percent=50,
        actual_hours_spent=2.0,
        blockers=["  Waiting on review  ", "  "],
        comment="Blocked waiting for review",
        updated_by="Alice",
    )
    s3 = update_task_progress(
        s2,
        task_id=1,
        status=TaskStatus.COMPLETED,
        progress_percent=100,
        actual_hours_spent=2.5,
        blockers=[],
        comment="Review passed and merged",
        updated_by="Alice",
    )

    tp = next(p for p in s3.task_progress if p.task_id == 1)
    assert tp.status == TaskStatus.COMPLETED
    assert tp.progress_percent == 100
    assert tp.actual_hours_spent == 2.5
    assert tp.blockers == []
    assert tp.comment == "Review passed and merged"
    assert tp.updated_at is not None
    assert len(s3.activity_history) == 3
    assert s3.activity_history[1].blockers == ["Waiting on review"]


@pytest.mark.parametrize(
    "status,percent",
    [
        (TaskStatus.PENDING, 10),
        (TaskStatus.PENDING, 100),
        (TaskStatus.IN_PROGRESS, 0),
        (TaskStatus.IN_PROGRESS, 100),
        (TaskStatus.IN_PROGRESS, -5),
        (TaskStatus.IN_PROGRESS, 105),
        (TaskStatus.BLOCKED, 100),
        (TaskStatus.COMPLETED, 99),
        (TaskStatus.COMPLETED, 0),
    ],
)
def test_invalid_status_and_percentage_combinations_rejected(status, percent):
    state = _make_state()
    with pytest.raises(ValueError):
        update_task_progress(
            state,
            task_id=1,
            status=status,
            progress_percent=percent,
        )
    with pytest.raises((ValidationError, ValueError)):
        TaskProgress(task_id=1, status=status, progress_percent=percent)


@pytest.mark.parametrize("bad_val", [float("nan"), float("inf"), float("-inf"), True])
def test_non_finite_progress_and_actual_hours_rejected(bad_val):
    state = _make_state()
    with pytest.raises(ValueError):
        update_task_progress(
            state,
            task_id=1,
            status=TaskStatus.IN_PROGRESS,
            progress_percent=bad_val,
        )
    with pytest.raises(ValueError):
        update_task_progress(
            state,
            task_id=1,
            status=TaskStatus.IN_PROGRESS,
            progress_percent=25,
            actual_hours_spent=bad_val,
        )


def test_reaching_estimated_hours_does_not_force_completion():
    state = _make_state()
    updated = update_task_progress(
        state,
        task_id=1,
        status=TaskStatus.IN_PROGRESS,
        progress_percent=60,
        actual_hours_spent=5.0,  # exceeds 2h estimate
    )
    tp = next(p for p in updated.task_progress if p.task_id == 1)
    assert tp.status == TaskStatus.IN_PROGRESS
    assert tp.progress_percent == 60
    assert tp.actual_hours_spent == 5.0


# ---------------------------------------------------------------------------
# 2. Hour-weighted project progress & zero effort edge case
# ---------------------------------------------------------------------------

def test_hour_weighted_project_progress_calculation():
    state = _make_state()
    # Complete Task 1 (2h out of 20h total) -> 10.0% project progress (not 50%)
    s1 = update_task_progress(
        state,
        task_id=1,
        status=TaskStatus.COMPLETED,
        progress_percent=100,
        actual_hours_spent=2,
    )
    # Spend 9h on Task 2 (18h estimate), reporting only 10% completion ->
    # (2*100 + 18*10) / 20 = 380 / 20 = 19.0%
    s2 = update_task_progress(
        s1,
        task_id=2,
        status=TaskStatus.IN_PROGRESS,
        progress_percent=10,
        actual_hours_spent=9,
    )

    assert calculate_project_progress(s1.plan, s1.task_progress) == 10.0
    assert calculate_project_progress(s2.plan, s2.task_progress) == 19.0

    report = generate_management_report(s2)
    assert report.progress.overall_progress_percent == 19.0


def test_zero_and_invalid_total_effort_handled_safely():
    zero_task = Task.model_construct(
        task_id=1,
        title="Zero Task",
        description="Edge case",
        required_skills=["Python"],
        estimated_hours=0.0,
        priority="High",
        dependencies=[],
    )
    zero_plan = ProjectPlan.model_construct(
        project_name="Zero Plan",
        project_summary="Zero total effort",
        total_estimated_hours=0.0,
        tasks=[zero_task],
        risks=[],
    )
    progress = [TaskProgress(task_id=1, status=TaskStatus.IN_PROGRESS, progress_percent=50)]
    assert calculate_project_progress(zero_plan, progress) == 0.0


# ---------------------------------------------------------------------------
# 3. Persistence across reload/restart, API validation, and assignment/schedule safety
# ---------------------------------------------------------------------------

def test_progress_persists_across_restart_and_preserves_assignments_and_schedule(tmp_path: Path):
    db_path = tmp_path / "progress_persist.db"
    store1 = SqliteStore(db_path)
    store1.import_demo_data()
    client1 = TestClient(create_app(store1))

    sessions = client1.get("/api/sessions").json()["sessions"]
    session_name = sessions[0]["name"]

    initial_session = store1.get_session(session_name)
    initial_assignments = [a.model_dump() for a in initial_session.management_state.assignments]
    initial_schedule = initial_session.work_schedule.model_dump()

    tasks = client1.get(f"/api/sessions/{session_name}/tasks").json()["tasks"]
    # Pick a task with no incomplete dependencies
    target = next(t for t in tasks if not t["dependencies"] and t["status"] != "completed")
    task_id = target["task_id"]

    # Update to Blocked with notes, hours, and blockers
    resp = client1.patch(
        f"/api/sessions/{session_name}/tasks/{task_id}/progress",
        json={
            "status": "blocked",
            "progress_percent": 30,
            "actual_hours_spent": 4.5,
            "comment": "Waiting for schema sign-off",
            "blockers": ["DBA approval pending", "Staging credentials needed"],
        },
    )
    assert resp.status_code == 200, resp.json()

    # Follow-up update omitting blockers must preserve existing blockers
    resp2 = client1.patch(
        f"/api/sessions/{session_name}/tasks/{task_id}/progress",
        json={
            "status": "blocked",
            "progress_percent": 35,
            "actual_hours_spent": 5.0,
            "comment": "Still waiting on DBA",
        },
    )
    assert resp2.status_code == 200

    # Verify API validation rejects invalid status/percent combo cleanly (HTTP 400)
    bad_resp = client1.patch(
        f"/api/sessions/{session_name}/tasks/{task_id}/progress",
        json={
            "status": "pending",
            "progress_percent": 50,
            "actual_hours_spent": 1,
        },
    )
    assert bad_resp.status_code == 400

    # Simulate application restart by constructing a brand new SqliteStore & app on db_path
    store2 = SqliteStore(db_path)
    client2 = TestClient(create_app(store2))

    reloaded_tasks = client2.get(f"/api/sessions/{session_name}/tasks").json()["tasks"]
    reloaded_task = next(t for t in reloaded_tasks if t["task_id"] == task_id)
    assert reloaded_task["status"] == "blocked"
    assert reloaded_task["progress_percent"] == 35
    assert reloaded_task["actual_hours_spent"] == 5.0
    assert reloaded_task["comment"] == "Still waiting on DBA"
    assert reloaded_task["blockers"] == ["DBA approval pending", "Staging credentials needed"]
    assert reloaded_task["updated_at"] is not None

    # Verify overview uses hour-weighted project progress
    overview = client2.get(f"/api/sessions/{session_name}/overview").json()
    expected_weighted = round(
        sum(t["estimated_hours"] * t["progress_percent"] for t in reloaded_tasks)
        / sum(t["estimated_hours"] for t in reloaded_tasks),
        1,
    )
    assert overview["progress"]["overall_percent"] == expected_weighted
    assert overview["progress"]["blocked"] >= 1

    # Verify assignments and work schedule remained completely intact
    reloaded_session = store2.get_session(session_name)
    assert [a.model_dump() for a in reloaded_session.management_state.assignments] == initial_assignments
    assert reloaded_session.work_schedule.model_dump() == initial_schedule

    # Verify activity history persisted
    activity = client2.get(f"/api/sessions/{session_name}/tasks/{task_id}/activity").json()
    assert len(activity["activities"]) >= 2
    assert activity["activities"][-1]["comment"] == "Still waiting on DBA"
