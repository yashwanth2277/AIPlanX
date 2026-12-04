import copy
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from agents.planner import create_project_plan
from agents.workflow import final_report_node
from api.main import create_app
from api.services import create_management_session
from api.sqlite_store import SqliteStore
from schemas.final_report import FinalProjectReport
from schemas.project_plan import ProjectPlan, Task
from schemas.task_breakdown import Subtask, TaskBreakdown
from schemas.team_workflow import TeamWorkflow
from utils.plan_validator import (
    PlanValidationError,
    validate_final_report,
    validate_project_plan,
)


def _valid_raw_plan() -> dict:
    return {
        "project_name": "Campus Portal",
        "project_summary": "A portal for campus operations",
        "total_estimated_hours": 18.0,
        "tasks": [
            {
                "task_id": 1,
                "title": "Design Schema",
                "description": "Design relational database tables",
                "required_skills": ["SQL", "PostgreSQL"],
                "estimated_hours": 6.0,
                "priority": "High",
                "dependencies": [],
            },
            {
                "task_id": 2,
                "title": "Build API",
                "description": "Implement FastAPI backend routes",
                "required_skills": ["Python", "FastAPI"],
                "estimated_hours": 8.0,
                "priority": "Medium",
                "dependencies": [1],
            },
            {
                "task_id": 3,
                "title": "Quantum Optimization",
                "description": "Apply specialized skill not in default roster",
                "required_skills": ["Rust", "Kubernetes"],
                "estimated_hours": 4.0,
                "priority": "low",
                "dependencies": [2],
            },
        ],
        "risks": ["Scope creep"],
    }


def _valid_breakdowns() -> list[dict]:
    return [
        {
            "task_id": 1,
            "task_title": "Design Schema",
            "parent_estimated_hours": 6.0,
            "subtasks": [
                {
                    "subtask_id": 1,
                    "title": "ERD",
                    "description": "Draw ERD",
                    "estimated_hours": 3.0,
                },
                {
                    "subtask_id": 2,
                    "title": "Migrations",
                    "description": "Write SQL migrations",
                    "estimated_hours": 3.0,
                },
            ],
        },
        {
            "task_id": 2,
            "task_title": "Build API",
            "parent_estimated_hours": 8.0,
            "subtasks": [
                {
                    "subtask_id": 1,
                    "title": "Routes",
                    "description": "Create endpoints",
                    "estimated_hours": 8.0,
                }
            ],
        },
        {
            "task_id": 3,
            "task_title": "Quantum Optimization",
            "parent_estimated_hours": 4.0,
            "subtasks": [
                {
                    "subtask_id": 1,
                    "title": "Setup Cluster",
                    "description": "Deploy cluster",
                    "estimated_hours": 4.0,
                }
            ],
        },
    ]


def test_valid_plan_and_final_report_accepted_without_mutation():
    raw = _valid_raw_plan()
    plan = validate_project_plan(raw, task_breakdowns=_valid_breakdowns())

    assert isinstance(plan, ProjectPlan)
    assert plan.tasks[2].priority == "low"
    assert plan.tasks[2].required_skills == ["Rust", "Kubernetes"]

    # Existing demo final_report.json must pass strict validation.
    demo_report = FinalProjectReport.model_validate_json(
        Path("final_report.json").read_text(encoding="utf-8")
    )
    assert validate_final_report(demo_report, require_breakdowns=True) is demo_report


def test_rejects_duplicate_task_ids():
    raw = _valid_raw_plan()
    raw["tasks"][1]["task_id"] = 1
    raw["tasks"][2]["dependencies"] = [1]

    with pytest.raises(PlanValidationError, match="Duplicate task ID: T1"):
        validate_project_plan(raw)


def test_rejects_missing_or_malformed_task_fields():
    raw = _valid_raw_plan()
    raw["tasks"][0]["title"] = "   "
    raw["tasks"][1]["description"] = ""
    raw["tasks"][2]["task_id"] = True

    with pytest.raises(PlanValidationError) as exc_info:
        validate_project_plan(raw)

    msg = str(exc_info.value)
    assert "missing a valid title" in msg
    assert "missing a valid description" in msg
    assert "invalid task ID" in msg


@pytest.mark.parametrize("bad_hours", [-4.0, 0.0, float("nan"), float("inf"), float("-inf"), True, "8"])
def test_rejects_invalid_estimated_hours(bad_hours):
    raw = _valid_raw_plan()
    raw["tasks"][1]["estimated_hours"] = bad_hours

    with pytest.raises(PlanValidationError, match="Task T2 has invalid estimated hours"):
        validate_project_plan(raw)


@pytest.mark.parametrize("bad_priority", ["Urgent", "Critical", "P0", "", "   ", 123, None])
def test_rejects_invalid_priority_values(bad_priority):
    raw = _valid_raw_plan()
    raw["tasks"][1]["priority"] = bad_priority

    with pytest.raises(PlanValidationError, match="Task T2 has an unsupported priority value"):
        validate_project_plan(raw)


def test_rejects_unknown_dependencies():
    raw = _valid_raw_plan()
    raw["tasks"][1]["dependencies"] = [99]

    with pytest.raises(PlanValidationError, match="Task T2 references unknown dependency T99"):
        validate_project_plan(raw)


def test_rejects_self_dependency():
    raw = _valid_raw_plan()
    raw["tasks"][1]["dependencies"] = [2]

    with pytest.raises(PlanValidationError, match="Task T2 cannot depend on itself"):
        validate_project_plan(raw)


def test_rejects_circular_dependencies_with_cycle_path():
    raw = _valid_raw_plan()
    raw["tasks"][0]["dependencies"] = [3]
    raw["tasks"][1]["dependencies"] = [1]
    raw["tasks"][2]["dependencies"] = [2]

    with pytest.raises(PlanValidationError, match=r"Circular dependency detected: T1 -> T3 -> T2 -> T1"):
        validate_project_plan(raw)


def test_rejects_duplicate_dependencies():
    raw = _valid_raw_plan()
    raw["tasks"][1]["dependencies"] = [1, 1]

    with pytest.raises(PlanValidationError, match="Task T2 contains duplicate dependency T1"):
        validate_project_plan(raw)


@pytest.mark.parametrize(
    "bad_skills,expected_fragment",
    [
        ([], "must have at least one required skill"),
        (["   "], "empty or non-string required_skills"),
        (["Python", 42], "empty or non-string required_skills"),
        ("Python", "must be a list of non-empty strings"),
        (None, "must be a list of non-empty strings"),
    ],
)
def test_rejects_invalid_required_skills_structures(bad_skills, expected_fragment):
    raw = _valid_raw_plan()
    raw["tasks"][0]["required_skills"] = bad_skills

    with pytest.raises(PlanValidationError, match=expected_fragment):
        validate_project_plan(raw)


def test_rejects_parent_subtask_hour_inconsistency_and_duplicate_subtasks():
    raw = _valid_raw_plan()
    breakdowns = _valid_breakdowns()

    # Subtask hours total 99 != parent 8.0 (construct bypassing Pydantic with model_construct)
    bd_obj = TaskBreakdown.model_construct(
        task_id=2,
        task_title="Build API",
        parent_estimated_hours=8.0,
        subtasks=[
            Subtask.model_construct(
                subtask_id=1,
                title="Part 1",
                description="First part",
                estimated_hours=99.0,
            ),
            Subtask.model_construct(
                subtask_id=1,  # duplicate subtask ID
                title="Part 2",
                description="Second part",
                estimated_hours=1.0,
            ),
        ],
    )
    mixed_breakdowns = [
        TaskBreakdown.model_validate(breakdowns[0]),
        bd_obj,
        TaskBreakdown.model_validate(breakdowns[2]),
    ]

    with pytest.raises(PlanValidationError) as exc_info:
        validate_project_plan(raw, task_breakdowns=mixed_breakdowns)

    msg = str(exc_info.value)
    assert "duplicate subtask ID: 1" in msg
    assert "subtask hours total" in msg


def test_rejects_mismatched_breakdown_parent_hours():
    raw = _valid_raw_plan()
    breakdowns = copy.deepcopy(_valid_breakdowns())
    breakdowns[0]["parent_estimated_hours"] = 12.0
    breakdowns[0]["subtasks"][0]["estimated_hours"] = 9.0

    with pytest.raises(PlanValidationError, match="does not match task estimated_hours"):
        validate_project_plan(raw, task_breakdowns=breakdowns)


def test_rejects_invalid_plan_before_workspace_initialization(tmp_path: Path):
    store = SqliteStore(tmp_path / "validation_gate.db")
    store.initialize()
    store.import_demo_data()

    demo_report = FinalProjectReport.model_validate_json(
        Path("final_report.json").read_text(encoding="utf-8")
    )

    # Construct an invalid FinalProjectReport bypassing Pydantic validation via model_construct
    bad_task = Task.model_construct(
        task_id=1,
        title="Broken Task",
        description="Has NaN hours and unknown dependency",
        required_skills=["Python"],
        estimated_hours=float("nan"),
        priority="InvalidPriority",
        dependencies=[999],
    )
    bad_plan = ProjectPlan.model_construct(
        project_name="Broken Plan",
        project_summary="Should be rejected",
        total_estimated_hours=10.0,
        tasks=[bad_task],
        risks=[],
    )
    bad_report = demo_report.model_copy(
        update={"project_plan": bad_plan, "task_breakdowns": []}
    )

    with pytest.raises(PlanValidationError):
        create_management_session(store, "should-not-create", bad_report)

    with pytest.raises(FileNotFoundError):
        store.get_session("should-not-create")


def test_planning_job_blocks_persistence_and_workspace_on_invalid_plan(tmp_path: Path):
    store = SqliteStore(tmp_path / "planning_gate.db")
    app = create_app(store)
    client = TestClient(app)

    demo_report = FinalProjectReport.model_validate_json(
        Path("final_report.json").read_text(encoding="utf-8")
    )
    bad_task = Task.model_construct(
        task_id=1,
        title="Circular Task",
        description="Depends on itself",
        required_skills=["Python"],
        estimated_hours=4.0,
        priority="High",
        dependencies=[1],
    )
    bad_plan = ProjectPlan.model_construct(
        project_name="Invalid Workflow Project",
        project_summary="Contains self-dependency",
        total_estimated_hours=4.0,
        tasks=[bad_task],
        risks=[],
    )
    bad_report = demo_report.model_copy(
        update={"project_plan": bad_plan, "task_breakdowns": []}
    )

    workflow = type(
        "Workflow",
        (),
        {
            "invoke": lambda self, state: {
                "final_report": bad_report,
                "project_plan": bad_plan,
                "resource_allocation": demo_report.resource_allocation,
            }
        },
    )()

    initial_project_count = len(store.list_projects())
    initial_session_count = len(store.list_sessions())

    with (
        patch("api.planning.build_project_workflow", return_value=workflow),
        patch("api.planning.Thread") as thread,
    ):
        thread.side_effect = lambda target, args, daemon: type(
            "T",
            (),
            {"start": lambda self: target(*args)},
        )()
        resp = client.post(
            "/api/projects/plan",
            json={
                "description": "Build an invalid project plan test.",
                "session_name": "invalidplan",
                "create_session": True,
            },
        )

    assert resp.status_code == 202
    job_id = resp.json()["job_id"]
    job_status = client.get(f"/api/projects/jobs/{job_id}").json()
    assert job_status["status"] == "failed"
    assert "cannot depend on itself" in job_status["error"]
    assert len(store.list_projects()) == initial_project_count
    assert len(store.list_sessions()) == initial_session_count


def test_valid_plan_passes_planner_and_final_report_node():
    raw = _valid_raw_plan()
    structured_llm = MagicMock()
    structured_llm.invoke.return_value = raw
    llm_mock = MagicMock()
    llm_mock.with_structured_output.return_value = structured_llm

    with patch("agents.planner.llm", llm_mock):
        plan = create_project_plan("Build campus portal")

    assert isinstance(plan, ProjectPlan)
    assert [t.task_id for t in plan.tasks] == [1, 2, 3]

    demo_report = FinalProjectReport.model_validate_json(
        Path("final_report.json").read_text(encoding="utf-8")
    )
    breakdowns = [TaskBreakdown.model_validate(b) for b in _valid_breakdowns()]
    state = {
        "project_plan": plan,
        "task_breakdowns": breakdowns,
        "risk_analysis": demo_report.risk_analysis,
        "schedule": demo_report.schedule,
        "resource_allocation": demo_report.resource_allocation,
        "progress_report": demo_report.progress_report,
        "recommendations": demo_report.recommendations,
    }
    output = final_report_node(state)
    assert isinstance(output["final_report"], FinalProjectReport)
    assert output["final_report"].project_plan == plan
