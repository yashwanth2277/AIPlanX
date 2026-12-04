from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class AlertType(str, Enum):
    OVERDUE_TASK = "overdue_task"
    BLOCKED_TASK = "blocked_task"
    DEPENDENCY_BOTTLENECK = "dependency_bottleneck"
    WORKLOAD_OVERLOAD = "workload_overload"
    WORKLOAD_IMBALANCE = "workload_imbalance"
    SCHEDULE_DELAY = "schedule_delay"
    STALLED_TASK = "stalled_task"


class AlertSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertStatus(str, Enum):
    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class ProjectAlert(BaseModel):
    alert_id: str = Field(min_length=1)
    alert_key: str = Field(min_length=1)
    project_id: int | None = None
    session_name: str = Field(min_length=1)
    alert_type: AlertType
    severity: AlertSeverity
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    task_id: int | None = None
    task_title: str | None = None
    employee_id: str | None = None
    employee_name: str | None = None
    status: AlertStatus = AlertStatus.ACTIVE
    detected_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    last_seen_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None
    occurrence_count: int = Field(default=1, ge=1)


class MonitoringSummary(BaseModel):
    total_alerts: int = Field(ge=0)
    active: int = Field(ge=0)
    acknowledged: int = Field(ge=0)
    resolved: int = Field(ge=0)
    by_severity: dict[str, int] = Field(default_factory=dict)


class MonitoringReport(BaseModel):
    session_name: str
    project_id: int | None = None
    evaluated_at: datetime
    summary: MonitoringSummary
    alerts: list[ProjectAlert] = Field(default_factory=list)
