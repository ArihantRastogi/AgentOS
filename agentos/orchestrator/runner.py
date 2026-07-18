"""Workflow DAG runner — publishes tasks to Kafka and tracks session state."""

from __future__ import annotations

import uuid

from agentos.messaging.envelope import MessageEnvelope, MessageTarget
from agentos.orchestrator.models import (
    StepResult,
    WorkflowDefinition,
    WorkflowSession,
    WorkflowStatus,
)


class WorkflowOrchestrator:
    """Executes workflow definitions step-by-step."""

    def __init__(self) -> None:
        self._sessions: dict[str, WorkflowSession] = {}

    def start(self, workflow: WorkflowDefinition, initial_payload: dict | None = None) -> WorkflowSession:
        session_id = f"sess_{uuid.uuid4().hex[:8]}"
        session = WorkflowSession(
            id=session_id,
            workflow=workflow,
            status=WorkflowStatus.RUNNING,
            current_step=workflow.entry_step,
        )
        session.append_log(f"Started workflow '{workflow.name}'")
        self._sessions[session_id] = session

        if initial_payload:
            session.results["_input"] = StepResult(
                step_id="_input",
                correlation_id="",
                status="completed",
                payload=initial_payload,
            )
        return session

    def build_task_envelope(
        self,
        session: WorkflowSession,
        step_id: str,
        payload: dict,
    ) -> MessageEnvelope:
        step = self._get_step(session, step_id)
        return MessageEnvelope(
            source=f"orchestrator:{session.id}",
            target=MessageTarget(agent=step.agent, capability=step.capability),
            payload=payload,
        )

    def record_reply(
        self,
        session_id: str,
        step_id: str,
        correlation_id: str,
        status: str,
        payload: dict,
        error: str | None = None,
    ) -> WorkflowSession:
        session = self._sessions[session_id]
        session.results[step_id] = StepResult(
            step_id=step_id,
            correlation_id=correlation_id,
            status=status,
            payload=payload,
            error=error,
        )
        session.append_log(f"Step '{step_id}' → {status}")
        return session

    def advance(self, session_id: str) -> WorkflowSession:
        session = self._sessions[session_id]
        steps = session.workflow.steps
        if session.current_step is None:
            session.status = WorkflowStatus.COMPLETED
            return session

        current_idx = next(
            (i for i, s in enumerate(steps) if s.id == session.current_step),
            -1,
        )
        if current_idx + 1 >= len(steps):
            session.current_step = None
            session.status = WorkflowStatus.COMPLETED
            session.append_log("Workflow completed")
        else:
            session.current_step = steps[current_idx + 1].id
            session.append_log(f"Advancing to step '{session.current_step}'")
        return session

    def fail(self, session_id: str, error: str) -> WorkflowSession:
        session = self._sessions[session_id]
        session.status = WorkflowStatus.FAILED
        session.errors.append(error)
        session.append_log(f"Workflow failed: {error}")
        return session

    def get_session(self, session_id: str) -> WorkflowSession:
        if session_id not in self._sessions:
            raise KeyError(f"Session {session_id} not found")
        return self._sessions[session_id]

    @staticmethod
    def _get_step(session: WorkflowSession, step_id: str):
        for step in session.workflow.steps:
            if step.id == step_id:
                return step
        raise KeyError(f"Step {step_id} not found in workflow")
