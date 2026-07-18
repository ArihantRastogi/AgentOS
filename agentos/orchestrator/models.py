"""Workflow orchestration models."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class WorkflowStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class WorkflowStep(BaseModel):
    id: str
    agent: str
    capability: str
    condition: str | None = None  # e.g. "result.category == 'urgent'"


class WorkflowDefinition(BaseModel):
    name: str
    steps: list[WorkflowStep]
    entry_step: str


class StepResult(BaseModel):
    step_id: str
    correlation_id: str
    status: str
    payload: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    completed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WorkflowSession(BaseModel):
    id: str
    workflow: WorkflowDefinition
    status: WorkflowStatus = WorkflowStatus.PENDING
    current_step: str | None = None
    results: dict[str, StepResult] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    log: list[str] = Field(default_factory=list)

    def append_log(self, message: str) -> None:
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        self.log.append(f"[{ts}] {message}")
