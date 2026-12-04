from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from api.sqlite_store import SqliteStore
from schemas.assignment import TaskAssignment
from schemas.employee import Employee
from schemas.monitoring import AlertSeverity, AlertStatus, AlertType
from schemas.project_management import (
    DelayRecord,
    ProjectManagementState,
    TaskActivity,
    TaskProgress,
    TaskStatus,
)
from schemas.project_plan import ProjectPlan, Task
from schemas.work_schedule import ScheduledTask, WeeklyAllocation, WorkSchedule
from utils.monitoring_engine import acknowledge_alert, run_project_monitoring


FIXED_NOW = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)


def _base_fixture():
    plan = ProjectPlan(
        project_name="Monitor Demo",
        project_summary="Deterministic monitoring fixture",
        total_estimated_hours=40,
        tasks=[
            Task(
                task_id=1,
                title="Schema Setup",
                description="Design DB schema",
                required_skills=["SQL"],
                estimated_hours=10,
                priority="High",
                dependencies=[],
            ),
            Task(
                task_id=2,
                title="API Layer",
                description="Implement endpoints",
                required_skills=["Python"],
                estimated_hours=20,
                priority="High",
                dependencies=[1],
            ),
            Task(
                task_id=3,
                title="Docs",
                description="Write documentation",
                required_skills=["Python"],
                estimated_hours=10,
                priority="Low",
                dependencies=[1],
            ),
        ],
    )
    employees = [
        Employee(
            employee_id="EMP1",
            employee_name="Alice",
            role="Backend",
            skills=["SQL", "Python"],
            experience=4,
            current_workload_percent=0,
            weekly_capacity_hours=40,
        ),
        Employee(
            employee_id="EMP2",
            employee_name="Bob",
            role="Backend",
            skills=["Python"],
            experience=3,
            current_workload_percent=0,
            weekly_capacity_hours=40,
        ),
    ]
    schedule = WorkSchedule(
        scheduled_tasks=[
            ScheduledTask(
                task_id=1,
                task_title="Schema Setup",
                employee_id="EMP1",
                employee_name="Alice",
                total_estimated_hours=10,
                weekly_allocations=[WeeklyAllocation(week=1, allocated_hours=10)],
                start_week=1,
                completion_week=1,
                assignment_reason="Matched SQL",
            ),
            ScheduledTask(
                task_id=2,
                task_title="API Layer",
                employee_id="EMP1",
                employee_name="Alice",
                total_estimated_hours=20,
                weekly_allocations=[WeeklyAllocation(week=2, allocated_hours=20)],
                start_week=2,
                completion_week=2,
                assignment_reason="Matched Python",
            ),
            ScheduledTask(
                task_id=3,
                task_title="Docs",
                employee_id="EMP2",
                employee_name="Bob",
                total_estimated_hours=10,
                weekly_allocations=[WeeklyAllocation(week=2, allocated_hours=10)],
                start_week=2,
                completion_week=2,
                assignment_reason="Matched Python",
            ),
        ]
    )
    state = ProjectManagementState(
        plan=plan,
        task_progress=[
            TaskProgress(task_id=1, updated_at=FIXED_NOW),
            TaskProgress(task_id=2, updated_at=FIXED_NOW),
            TaskProgress(task_id=3, updated_at=FIXED_NOW),
        ],
        assignments=[
            TaskAssignment(
                task_id=1,
                task_title="Schema Setup",
                employee_id="EMP1",
                employee_name="Alice",
                match_score=0.9,
                assignment_reason="Matched",
            ),
            TaskAssignment(
                task_id=2,
                task_title="API Layer",
                employee_id="EMP1",
                employee_name="Alice",
                match_score=0.9,
                assignment_reason="Matched",
            ),
            TaskAssignment(
                task_id=3,
                task_title="Docs",
                employee_id="EMP2",
                employee_name="Bob",
                match_score=0.9,
                assignment_reason="Matched",
            ),
        ],
    )
    return state, schedule, employees


def test_healthy_pending_plan_emits_no_false_positive_alerts():
    state, schedule, employees = _base_fixture()
    updated, report = run_project_monitoring(
        state=state,
        work_schedule=schedule,
        employees=employees,
        session_name="demo",
        as_of=FIXED_NOW,
    )
    assert report.alerts == []
    assert report.summary.total_alerts == 0
    assert updated.task_progress == state.task_progress
    assert updated.assignments == state.assignments


def test_overdue_rule_requires_explicit_week_and_detects_overdue():
    state, schedule, employees = _base_fixture()
    # Without current_week, no overdue alert is invented
    _, report_no_week = run_project_monitoring(
        state=state,
        work_schedule=schedule,
        employees=employees,
        session_name="demo",
        as_of=FIXED_NOW,
    )
    assert not any(a.alert_type == AlertType.OVERDUE_TASK for a in report_no_week.alerts)

    # At Week 3, Task 1 (week 1), Task 2 (week 2), Task 3 (week 2) are all overdue
    _, report_week3 = run_project_monitoring(
        state=state,
        work_schedule=schedule,
        employees=employees,
        session_name="demo",
        current_week=3,
        as_of=FIXED_NOW,
    )
    overdue = {a.task_id: a for a in report_week3.alerts if a.alert_type == AlertType.OVERDUE_TASK}
    assert set(overdue.keys()) == {1, 2, 3}
    assert overdue[1].severity == AlertSeverity.CRITICAL  # 2 weeks overdue + High
    assert overdue[3].severity == AlertSeverity.HIGH  # 1 week overdue + Low


def test_blocked_and_grouped_dependency_bottleneck_rules():
    state, schedule, employees = _base_fixture()
    state.task_progress[0] = TaskProgress(
        task_id=1,
        status=TaskStatus.BLOCKED,
        progress_percent=40,
        blockers=["Waiting on security sign-off"],
        updated_at=FIXED_NOW,
    )

    _, report = run_project_monitoring(
        state=state,
        work_schedule=schedule,
        employees=employees,
        session_name="demo",
        as_of=FIXED_NOW,
    )
    blocked = [a for a in report.alerts if a.alert_type == AlertType.BLOCKED_TASK]
    bottlenecks = [a for a in report.alerts if a.alert_type == AlertType.DEPENDENCY_BOTTLENECK]

    assert len(blocked) == 1
    assert blocked[0].task_id == 1
    assert blocked[0].severity == AlertSeverity.CRITICAL
    assert "Waiting on security sign-off" in blocked[0].description

    # Only ONE grouped bottleneck alert for upstream T1, mentioning both T2 and T3
    assert len(bottlenecks) == 1
    assert bottlenecks[0].task_id == 1
    assert bottlenecks[0].severity == AlertSeverity.CRITICAL
    assert "T2" in bottlenecks[0].description and "T3" in bottlenecks[0].description


def test_workload_overload_and_imbalance_rules():
    state, schedule, employees = _base_fixture()
    # Give Alice 50h in Week 1 (exceeding 40h capacity) and Bob 0h (100% vs 0% -> imbalance)
    # Plus add an unavailable employee EMP3 (100% existing workload in 1-week horizon) who must be ignored
    unavailable_emp = Employee(
        employee_id="EMP3",
        employee_name="Charlie",
        role="Backend",
        skills=["Python"],
        experience=5,
        current_workload_percent=100,
        weekly_capacity_hours=40,
    )
    overloaded_schedule = WorkSchedule(
        scheduled_tasks=[
            ScheduledTask(
                task_id=1,
                task_title="Schema Setup",
                employee_id="EMP1",
                employee_name="Alice",
                total_estimated_hours=25,
                weekly_allocations=[WeeklyAllocation(week=1, allocated_hours=25)],
                start_week=1,
                completion_week=1,
                assignment_reason="Test",
            ),
            ScheduledTask(
                task_id=2,
                task_title="API Layer",
                employee_id="EMP1",
                employee_name="Alice",
                total_estimated_hours=25,
                weekly_allocations=[WeeklyAllocation(week=1, allocated_hours=25)],
                start_week=1,
                completion_week=1,
                assignment_reason="Test",
            ),
            ScheduledTask(
                task_id=3,
                task_title="Docs",
                employee_id="EMP2",
                employee_name="Bob",
                total_estimated_hours=4,
                weekly_allocations=[WeeklyAllocation(week=1, allocated_hours=4)],
                start_week=1,
                completion_week=1,
                assignment_reason="Test",
            ),
        ]
    )

    _, report = run_project_monitoring(
        state=state,
        work_schedule=overloaded_schedule,
        employees=[*employees, unavailable_emp],
        session_name="demo",
        as_of=FIXED_NOW,
    )
    overloads = [a for a in report.alerts if a.alert_type == AlertType.WORKLOAD_OVERLOAD]
    imbalances = [a for a in report.alerts if a.alert_type == AlertType.WORKLOAD_IMBALANCE]

    assert len(overloads) == 1
    assert overloads[0].employee_id == "EMP1"
    assert overloads[0].severity == AlertSeverity.HIGH  # 50h / 40h = 1.25x

    assert len(imbalances) == 1
    assert imbalances[0].severity == AlertSeverity.HIGH
    assert "Charlie" not in imbalances[0].description  # unavailable ignored
    assert "Alice" in imbalances[0].description and "Bob" in imbalances[0].description


def test_schedule_delay_and_stalled_task_rules():
    state, schedule, employees = _base_fixture()
    stale_time = FIXED_NOW - timedelta(hours=160)  # > 2 * 72h -> HIGH severity
    state.task_progress[0] = TaskProgress(
        task_id=1,
        status=TaskStatus.IN_PROGRESS,
        progress_percent=50,
        actual_hours_spent=16,  # > 1.5 * 10h -> CRITICAL schedule delay
        delays=[DelayRecord(task_id=1, delay_hours=4, reason="Slow query debugging")],
        updated_at=stale_time,
    )
    state.activity_history.append(
        TaskActivity(
            task_id=1,
            status=TaskStatus.IN_PROGRESS,
            progress_percent=50,
            actual_hours_spent=16,
            recorded_at=stale_time,
        )
    )

    _, report = run_project_monitoring(
        state=state,
        work_schedule=schedule,
        employees=employees,
        session_name="demo",
        as_of=FIXED_NOW,
        stall_threshold_hours=72.0,
    )
    delays = [a for a in report.alerts if a.alert_type == AlertType.SCHEDULE_DELAY]
    stalled = [a for a in report.alerts if a.alert_type == AlertType.STALLED_TASK]

    assert len(delays) == 1
    assert delays[0].task_id == 1
    assert delays[0].severity == AlertSeverity.CRITICAL

    assert len(stalled) == 1
    assert stalled[0].task_id == 1
    assert stalled[0].severity == AlertSeverity.HIGH


def test_alert_lifecycle_deduplication_ack_resolve_reopen_without_mutating_workspace():
    state, schedule, employees = _base_fixture()
    # 1. Trigger blocked alert on Task 1
    state.task_progress[0] = TaskProgress(
        task_id=1,
        status=TaskStatus.BLOCKED,
        progress_percent=30,
        blockers=["Missing credentials"],
        updated_at=FIXED_NOW,
    )
    s1, r1 = run_project_monitoring(
        state=state,
        work_schedule=schedule,
        employees=employees,
        session_name="demo",
        as_of=FIXED_NOW,
    )
    assert r1.summary.active == 2  # blocked_task + dependency_bottleneck
    blocked_id = next(a.alert_id for a in r1.alerts if a.alert_type == AlertType.BLOCKED_TASK)

    # 2. Re-running monitoring must NOT create duplicates
    s2, r2 = run_project_monitoring(
        state=s1,
        work_schedule=schedule,
        employees=employees,
        session_name="demo",
        as_of=FIXED_NOW + timedelta(hours=1),
    )
    assert len(r2.alerts) == 2

    # 3. Acknowledge alert, re-run monitoring -> stays ACKNOWLEDGED
    s3, acked = acknowledge_alert(s2, blocked_id, now=FIXED_NOW + timedelta(hours=2))
    assert acked.status == AlertStatus.ACKNOWLEDGED
    s4, r4 = run_project_monitoring(
        state=s3,
        work_schedule=schedule,
        employees=employees,
        session_name="demo",
        as_of=FIXED_NOW + timedelta(hours=3),
    )
    acked_after = next(a for a in r4.alerts if a.alert_id == blocked_id)
    assert acked_after.status == AlertStatus.ACKNOWLEDGED
    assert len(r4.alerts) == 2

    # 4. Condition clears (Task 1 becomes In Progress) -> alerts resolve
    s4.task_progress[0] = TaskProgress(
        task_id=1,
        status=TaskStatus.IN_PROGRESS,
        progress_percent=50,
        updated_at=FIXED_NOW + timedelta(hours=4),
    )
    s5, r5 = run_project_monitoring(
        state=s4,
        work_schedule=schedule,
        employees=employees,
        session_name="demo",
        as_of=FIXED_NOW + timedelta(hours=4),
    )
    assert r5.summary.active == 0
    assert r5.summary.resolved == 2
    assert next(a for a in r5.alerts if a.alert_id == blocked_id).resolved_at is not None

    # 5. Condition recurs -> resolved alert reopens with incremented occurrence_count
    s5.task_progress[0] = TaskProgress(
        task_id=1,
        status=TaskStatus.BLOCKED,
        progress_percent=50,
        blockers=["Blocked again"],
        updated_at=FIXED_NOW + timedelta(hours=5),
    )
    s6, r6 = run_project_monitoring(
        state=s5,
        work_schedule=schedule,
        employees=employees,
        session_name="demo",
        as_of=FIXED_NOW + timedelta(hours=5),
    )
    reopened = next(a for a in r6.alerts if a.alert_id == blocked_id)
    assert reopened.status == AlertStatus.ACTIVE
    assert reopened.occurrence_count == 2
    assert reopened.resolved_at is None
    assert reopened.acknowledged_at is None

    # Non-mutation check: progress & assignments untouched by monitoring calls
    assert s6.assignments == state.assignments


def test_monitoring_api_persistence_across_restart_and_error_handling(tmp_path: Path):
    db_path = tmp_path / "monitoring_api.db"
    store1 = SqliteStore(db_path)
    store1.import_demo_data()
    client1 = TestClient(create_app(store1))

    session_name = client1.get("/api/sessions").json()["sessions"][0]["name"]
    tasks = client1.get(f"/api/sessions/{session_name}/tasks").json()["tasks"]
    target_id = next(t["task_id"] for t in tasks if not t["dependencies"] and t["status"] != "completed")

    # Block a task via progress endpoint
    patch_resp = client1.patch(
        f"/api/sessions/{session_name}/tasks/{target_id}/progress",
        json={
            "status": "blocked",
            "progress_percent": 25,
            "actual_hours_spent": 3,
            "blockers": ["External vendor delay"],
        },
    )
    assert patch_resp.status_code == 200

    # Validation check on monitor parameters
    bad_monitor = client1.post(
        f"/api/sessions/{session_name}/monitor",
        json={"current_week": 0, "stall_threshold_hours": -5},
    )
    assert bad_monitor.status_code == 422

    # Run monitoring via API
    mon_resp = client1.post(f"/api/sessions/{session_name}/monitor", json={})
    assert mon_resp.status_code == 200
    mon_body = mon_resp.json()
    blocked_alert = next(
        a for a in mon_body["alerts"]
        if a["alert_type"] == "blocked_task" and a["task_id"] == target_id
    )

    # Acknowledge alert via API
    ack_resp = client1.post(
        f"/api/sessions/{session_name}/alerts/{blocked_alert['alert_id']}/acknowledge"
    )
    assert ack_resp.status_code == 200
    assert ack_resp.json()["alert"]["status"] == "acknowledged"

    # Unknown alert returns 404
    missing_ack = client1.post(
        f"/api/sessions/{session_name}/alerts/nonexistent_alert/acknowledge"
    )
    assert missing_ack.status_code == 404

    # Simulate restart with fresh SqliteStore and app instance
    store2 = SqliteStore(db_path)
    client2 = TestClient(create_app(store2))

    alerts_resp = client2.get(f"/api/sessions/{session_name}/alerts?status=acknowledged")
    assert alerts_resp.status_code == 200
    acked_list = alerts_resp.json()["alerts"]
    assert any(a["alert_id"] == blocked_alert["alert_id"] for a in acked_list)

    # Unblock task -> monitoring resolves alert -> acknowledging resolved alert fails (400)
    client2.patch(
        f"/api/sessions/{session_name}/tasks/{target_id}/progress",
        json={"status": "in_progress", "progress_percent": 50, "blockers": []},
    )
    client2.post(f"/api/sessions/{session_name}/monitor", json={})

    resolved_ack = client2.post(
        f"/api/sessions/{session_name}/alerts/{blocked_alert['alert_id']}/acknowledge"
    )
    assert resolved_ack.status_code == 400
