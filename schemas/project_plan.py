
import math

from pydantic import BaseModel, Field, field_validator, model_validator

VALID_TASK_PRIORITIES = {"high", "medium", "low"}


class Task(BaseModel):
    task_id: int
    title: str
    description: str
    required_skills: list[str] = Field(default_factory=list)
    estimated_hours: float = Field(gt=0)
    priority: str
    dependencies: list[int] = Field(default_factory=list)

    @field_validator("task_id", mode="before")
    @classmethod
    def validate_task_id(cls, value):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"Invalid task ID: {value!r} (must be a positive integer)")
        return value

    @field_validator("title", "description", mode="before")
    @classmethod
    def validate_non_empty_text(cls, value, info):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Task {info.field_name} cannot be empty")
        return value.strip()

    @field_validator("estimated_hours", mode="before")
    @classmethod
    def validate_estimated_hours(cls, value):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(
                f"Task has invalid estimated hours: {value!r} (must be a finite positive number)"
            )
        return float(value)

    @field_validator("priority", mode="before")
    @classmethod
    def validate_priority(cls, value):
        if (
            not isinstance(value, str)
            or not value.strip()
            or value.strip().casefold() not in VALID_TASK_PRIORITIES
        ):
            raise ValueError(
                f"Task has an unsupported priority value: {value!r} (expected High, Medium, or Low)"
            )
        return value.strip()

    @field_validator("dependencies", mode="before")
    @classmethod
    def validate_dependencies_list(cls, value):
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("dependencies must be a list of task IDs")
        seen: set[int] = set()
        for dep in value:
            if isinstance(dep, bool) or not isinstance(dep, int) or dep <= 0:
                raise ValueError(f"Invalid dependency task ID: {dep!r}")
            if dep in seen:
                raise ValueError(f"Duplicate dependency reference: T{dep}")
            seen.add(dep)
        return value

    @model_validator(mode="after")
    def validate_required_skills(self):
        self.required_skills = [
            skill.strip()
            for skill in self.required_skills
            if isinstance(skill, str) and skill.strip()
        ]

        if not self.required_skills:
            raise ValueError(
                f"Task {self.task_id} must have at least one required skill"
            )

        return self


class ProjectPlan(BaseModel):
    project_name: str
    project_summary: str
    total_estimated_hours: float
    tasks: list[Task] = Field(min_length=1)
    risks: list[str] = Field(default_factory=list)

    @field_validator("project_name", "project_summary", mode="before")
    @classmethod
    def validate_project_text(cls, value, info):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{info.field_name} cannot be empty")
        return value.strip()

    @field_validator("total_estimated_hours", mode="before")
    @classmethod
    def validate_finite_total_hours(cls, value):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(
                f"Invalid total_estimated_hours: {value!r} (must be a finite positive number)"
            )
        return float(value)

    @model_validator(mode="after")
    def validate_unique_task_ids(self):
        seen: set[int] = set()
        for task in self.tasks:
            if task.task_id in seen:
                raise ValueError(
                    f"Task IDs must be unique (duplicate task ID: T{task.task_id})"
                )
            seen.add(task.task_id)

        return self

    @model_validator(mode="after")
    def validate_task_dependencies(self):
        task_ids = {task.task_id for task in self.tasks}

        for task in self.tasks:
            for dependency_id in task.dependencies:
                if dependency_id == task.task_id:
                    raise ValueError(
                        f"Task T{task.task_id} cannot depend on itself"
                    )

                if dependency_id not in task_ids:
                    raise ValueError(
                        f"Task T{task.task_id} references unknown "
                        f"non-existent task {dependency_id}"
                    )

        return self

    @model_validator(mode="after")
    def validate_no_circular_dependencies(self):
        dependencies = {
            task.task_id: task.dependencies
            for task in self.tasks
        }

        visited: set[int] = set()
        stack: list[int] = []
        on_stack: set[int] = set()

        def find_cycle(task_id: int) -> list[int] | None:
            visited.add(task_id)
            stack.append(task_id)
            on_stack.add(task_id)

            for dependency_id in dependencies[task_id]:
                if dependency_id in on_stack:
                    idx = stack.index(dependency_id)
                    return [*stack[idx:], dependency_id]
                if dependency_id not in visited:
                    cycle = find_cycle(dependency_id)
                    if cycle is not None:
                        return cycle

            stack.pop()
            on_stack.remove(task_id)
            return None

        for task_id in dependencies:
            if task_id not in visited:
                cycle = find_cycle(task_id)
                if cycle is not None:
                    cycle_str = " -> ".join(f"T{tid}" for tid in cycle)
                    raise ValueError(
                        f"Task dependencies must not contain a cycle: "
                        f"Circular dependency detected: {cycle_str}"
                    )

        return self

    @model_validator(mode="after")
    def validate_total_estimated_hours(self):
        actual_total = sum(
            task.estimated_hours for task in self.tasks
        )

        if abs(actual_total - self.total_estimated_hours) > 0.01:
            raise ValueError(
                "Total estimated hours must equal the sum of task hours"
            )

        return self
