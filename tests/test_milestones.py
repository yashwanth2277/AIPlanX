from datetime import date

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from api.sqlite_store import SqliteStore
from schemas.assignment import TaskAssignment
from schemas.employee import Employee, EmployeeRoster
from schemas.milestones import Deliverable, DeliverableStatus, Milestone, MilestoneStatus
from schemas.project_management import (
    ProjectManagementState,
    TaskProgress,
    TaskStatus,
)
from schemas.project_plan import ProjectPlan, Task
from utils.milestone_engine import (
    create_deliverable,
    create_milestone,
    delete_deliverable,
    delete_milestone,
    serialize_milestone,
    summarize_milestones_and_deliverables,
    update_deliverable,
    update_milestone,
)
from utils.project_management_engine import record_task_delay, update_task_progress
from utils.reassignment_engine import add_collaborator, reassign_task, remove_collaborator


def _make_state() -> ProjectManagementState:
    plan = ProjectPlan(
        project_name="Milestones Demo",
        project_summary="Project for milestone and deliverable testing",
        total_estimated_hours=20,
        tasks=[
            Task(
                task_id=1,
                title="Design API",
                description="Define REST contracts",
                required_skills=["Python"],
                estimated_hours=8,
                priority="High",
                dependencies=[],
            ),
            Task(
                task_id=2,
                title="Build UI",
                description="Implement frontend views",
                required_skills=["React"],
                estimated_hours=12,
                priority="Medium",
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
                task_title="Design API",
                employee_id="EMP001",
                employee_name="Alice",
                match_score=0.95,
                assignment_reason="Skill match",
            ),
            TaskAssignment(
                task_id=2,
                task_title="Build UI",
                employee_id="EMP002",
                employee_name="Bob",
                match_score=0.9,
                assignment_reason="Skill match",
            ),
        ],
    )


def _make_client(tmp_path):
    db_path = tmp_path / "milestones.db"
    store = SqliteStore(db_path)
    return TestClient(create_app(store)), db_path


def _seed_session_name(client: TestClient) -> str:
    sessions = client.get("/api/sessions").json()["sessions"]
    assert sessions
    return sessions[0]["name"]


# --------------------------------------------------------------------------- #
# Engine & Domain Logic Tests
# --------------------------------------------------------------------------- #


def test_milestone_crud_linked_sync_and_manual_completion():
    state = _make_state()

    # Create linked milestone -> starts upcoming with explicit target_date
    state, m1 = create_milestone(
        state,
        title="Core Engine Ready",
        description="Complete initial core tasks",
        target_week=2,
        target_date=date(2026, 7, 15),
        linked_task_ids=[1, 2],
    )
    assert m1.milestone_id == "M1"
    assert m1.status == MilestoneStatus.UPCOMING
    assert m1.completed_at is None
    assert m1.target_date == date(2026, 7, 15)

    # Cannot force completion while linked tasks are incomplete
    with pytest.raises(ValueError, match="not completed"):
        update_milestone(state, "M1", status=MilestoneStatus.COMPLETED)

    # Progress first task -> milestone auto-moves to in_progress
    state = update_task_progress(state, 1, status=TaskStatus.IN_PROGRESS, progress_percent=50.0)
    m1_after_start = next(m for m in state.milestones if m.milestone_id == "M1")
    assert m1_after_start.status == MilestoneStatus.IN_PROGRESS
    assert m1_after_start.completed_at is None

    # Complete both tasks -> milestone auto-completes with timestamp
    state = update_task_progress(state, 1, status=TaskStatus.COMPLETED, progress_percent=100.0)
    state = update_task_progress(state, 2, status=TaskStatus.COMPLETED, progress_percent=100.0)
    m1_done = next(m for m in state.milestones if m.milestone_id == "M1")
    assert m1_done.status == MilestoneStatus.COMPLETED
    assert m1_done.completed_at is not None

    # Create taskless milestone -> supports manual completion
    state, m2 = create_milestone(
        state,
        title="Stakeholder Sign-Off",
        linked_task_ids=[],
        status=MilestoneStatus.UPCOMING,
    )
    assert m2.milestone_id == "M2"
    state, m2_done = update_milestone(state, "M2", status=MilestoneStatus.COMPLETED)
    assert m2_done.status == MilestoneStatus.COMPLETED
    assert m2_done.completed_at is not None

    # Linking a pending task after manual completion reopens cleanly when status is omitted
    state2 = _make_state()
    state2, m_unlinked = create_milestone(state2, title="Temp", status=MilestoneStatus.COMPLETED)
    assert m_unlinked.status == MilestoneStatus.COMPLETED
    state2, m_reopened = update_milestone(state2, "M1", linked_task_ids=[1])
    assert m_reopened.status == MilestoneStatus.UPCOMING
    assert m_reopened.completed_at is None


def test_deliverable_status_timestamps_and_milestone_deletion_cleanup():
    state = _make_state()

    state, m1 = create_milestone(state, title="Phase 1 Gate")
    state, d1 = create_deliverable(
        state,
        title="Architecture Spec",
        category="Documentation",
        milestone_id=m1.milestone_id,
        linked_task_ids=[1],
        due_week=2,
        due_date=date(2026, 8, 1),
    )
    assert d1.deliverable_id == "D1"
    assert d1.status == DeliverableStatus.PENDING
    assert d1.submitted_at is None
    assert d1.accepted_at is None

    # Submit -> sets submitted_at only
    state, d1_sub = update_deliverable(state, "D1", status=DeliverableStatus.SUBMITTED)
    assert d1_sub.submitted_at is not None
    assert d1_sub.accepted_at is None

    # Accept -> preserves submitted_at and sets accepted_at
    state, d1_acc = update_deliverable(state, "D1", status=DeliverableStatus.ACCEPTED)
    assert d1_acc.submitted_at == d1_sub.submitted_at
    assert d1_acc.accepted_at is not None

    # Revert to in_progress -> clears submission/acceptance timestamps
    state, d1_reopen = update_deliverable(state, "D1", status=DeliverableStatus.IN_PROGRESS)
    assert d1_reopen.submitted_at is None
    assert d1_reopen.accepted_at is None

    # Deleting milestone clears dangling milestone_id reference on deliverables
    state = delete_milestone(state, "M1")
    d1_after_del = next(d for d in state.deliverables if d.deliverable_id == "D1")
    assert d1_after_del.milestone_id is None

    # Deleting deliverable removes it
    state = delete_deliverable(state, "D1")
    assert state.deliverables == []


def test_state_transitions_preserve_milestones_and_deliverables():
    state = _make_state()
    roster = EmployeeRoster(
        employees=[
            Employee(
                employee_id="EMP001",
                employee_name="Alice",
                role="Backend Engineer",
                skills=["Python", "React"],
                experience=5.0,
                current_workload_percent=20.0,
                weekly_capacity_hours=40.0,
            ),
            Employee(
                employee_id="EMP002",
                employee_name="Bob",
                role="Fullstack Engineer",
                skills=["Python", "React"],
                experience=4.0,
                current_workload_percent=20.0,
                weekly_capacity_hours=40.0,
            ),
        ]
    )

    state, _ = create_milestone(state, title="Keep Me", linked_task_ids=[1])
    state, _ = create_deliverable(state, title="Keep Deliverable", milestone_id="M1")

    state = record_task_delay(state, 1, 2.0, "Vendor API delay")
    assert len(state.milestones) == 1
    assert len(state.deliverables) == 1

    state = add_collaborator(state, roster, 1, "EMP002", "Extra support")
    assert len(state.milestones) == 1
    assert len(state.deliverables) == 1

    state = remove_collaborator(state, 1, "EMP002", "Done supporting")
    assert len(state.milestones) == 1
    assert len(state.deliverables) == 1

    state = reassign_task(state, roster, 1, "EMP002", "Load balance")
    assert len(state.milestones) == 1
    assert len(state.deliverables) == 1


def test_missing_linked_task_handled_safely_in_serialization_and_sync():
    state = _make_state()

    # Simulate stale linked task ID (e.g., 99999) present in persisted data
    stale_milestone = Milestone(
        milestone_id="M1",
        title="Legacy Milestone",
        linked_task_ids=[99999],
        status=MilestoneStatus.UPCOMING,
    )
    state = state.model_copy(update={"milestones": [stale_milestone]})
    serialized = serialize_milestone(stale_milestone, state)
    assert serialized["linked_tasks"] == []
    assert serialized["total_linked_tasks"] == 0
    assert serialized["progress_percent"] == 0.0
    summary = summarize_milestones_and_deliverables(state)
    assert summary["milestones"]["total"] == 1


def test_duplicate_milestone_or_deliverable_ids_rejected():
    state = _make_state()

    with pytest.raises(ValueError, match="Milestone IDs must be unique"):
        ProjectManagementState(
            **{
                **state.model_dump(),
                "milestones": [
                    Milestone(milestone_id="M1", title="First"),
                    Milestone(milestone_id="M1", title="Duplicate"),
                ],
            }
        )

    with pytest.raises(ValueError, match="Deliverable IDs must be unique"):
        ProjectManagementState(
            **{
                **state.model_dump(),
                "deliverables": [
                    Deliverable(deliverable_id="D1", title="First"),
                    Deliverable(deliverable_id="D1", title="Duplicate"),
                ],
            }
        )


# --------------------------------------------------------------------------- #
# API, Validation & SQLite Persistence Tests
# --------------------------------------------------------------------------- #


def test_milestones_and_deliverables_api_crud_persistence_and_overview(tmp_path):
    client, db_path = _make_client(tmp_path)
    session_name = _seed_session_name(client)
    tasks_before = client.get(f"/api/sessions/{session_name}/tasks").json()["tasks"]
    schedule_before = client.get(f"/api/sessions/{session_name}/schedule").json()["scheduled_tasks"]
    tid = tasks_before[0]["task_id"]

    # Initially empty
    initial = client.get(f"/api/sessions/{session_name}/milestones")
    assert initial.status_code == 200
    assert initial.json()["milestones"] == []
    assert initial.json()["deliverables"] == []

    # Invalid linked task rejected with 400; empty title rejected with 422
    bad_m = client.post(
        f"/api/sessions/{session_name}/milestones",
        json={"title": "Invalid Ref", "linked_task_ids": [999999]},
    )
    assert bad_m.status_code == 400
    empty_m = client.post(
        f"/api/sessions/{session_name}/milestones",
        json={"title": ""},
    )
    assert empty_m.status_code == 422

    # Create milestone
    created_m = client.post(
        f"/api/sessions/{session_name}/milestones",
        json={
            "title": "Alpha Demo",
            "description": "Demonstrate end-to-end flow",
            "target_week": 2,
            "target_date": "2026-09-01",
            "linked_task_ids": [tid],
        },
    )
    assert created_m.status_code == 201
    milestone_id = created_m.json()["milestone"]["milestone_id"]
    assert milestone_id == "M1"
    assert created_m.json()["milestone"]["target_date"] == "2026-09-01"

    # Cannot link deliverable to unknown milestone -> 400
    bad_d = client.post(
        f"/api/sessions/{session_name}/deliverables",
        json={"title": "Bad Deliv", "milestone_id": "M999"},
    )
    assert bad_d.status_code == 400

    # Create deliverable linked to M1 and task
    created_d = client.post(
        f"/api/sessions/{session_name}/deliverables",
        json={
            "title": "Demo Deck",
            "category": "Presentation",
            "milestone_id": milestone_id,
            "linked_task_ids": [tid],
            "due_week": 2,
            "due_date": "2026-09-01",
            "status": "submitted",
        },
    )
    assert created_d.status_code == 201
    deliverable_id = created_d.json()["deliverable"]["deliverable_id"]
    assert deliverable_id == "D1"
    assert created_d.json()["deliverable"]["submitted_at"] is not None
    assert created_d.json()["deliverable"]["milestone_title"] == "Alpha Demo"

    # Patch deliverable -> accepted
    patched_d = client.patch(
        f"/api/sessions/{session_name}/deliverables/{deliverable_id}",
        json={"status": "accepted"},
    )
    assert patched_d.status_code == 200
    assert patched_d.json()["deliverable"]["accepted_at"] is not None

    # Overview includes milestones_summary
    overview = client.get(f"/api/sessions/{session_name}/overview")
    assert overview.status_code == 200
    msummary = overview.json()["milestones_summary"]
    assert msummary["milestones"]["total"] == 1
    assert msummary["deliverables"]["total"] == 1
    assert msummary["deliverables"]["accepted"] == 1

    # Reload via a fresh SqliteStore + app instance (simulating server restart)
    reloaded_store = SqliteStore(db_path)
    reloaded_client = TestClient(create_app(reloaded_store))
    reloaded = reloaded_client.get(f"/api/sessions/{session_name}/milestones")
    assert reloaded.status_code == 200
    assert len(reloaded.json()["milestones"]) == 1
    assert len(reloaded.json()["deliverables"]) == 1
    assert reloaded_client.get(f"/api/sessions/{session_name}/tasks").json()["tasks"] == tasks_before
    assert reloaded_client.get(f"/api/sessions/{session_name}/schedule").json()["scheduled_tasks"] == schedule_before

    # Delete milestone -> returns 204 and clears deliverable's milestone_id
    del_m = reloaded_client.delete(f"/api/sessions/{session_name}/milestones/{milestone_id}")
    assert del_m.status_code == 204
    after_m_del = reloaded_client.get(f"/api/sessions/{session_name}/milestones").json()
    assert after_m_del["milestones"] == []
    assert after_m_del["deliverables"][0]["milestone_id"] is None

    # Delete deliverable -> returns 204, deleting again -> 404
    del_d = reloaded_client.delete(f"/api/sessions/{session_name}/deliverables/{deliverable_id}")
    assert del_d.status_code == 204
    del_d_again = reloaded_client.delete(f"/api/sessions/{session_name}/deliverables/{deliverable_id}")
    assert del_d_again.status_code == 404
