"""Workflow execution service — runs multi-agent pipelines over Kafka."""

from __future__ import annotations

from agentos.messaging.task_client import TaskClient
from agentos.orchestrator.models import WorkflowDefinition, WorkflowSession, WorkflowStatus
from agentos.orchestrator.runner import WorkflowOrchestrator


class WorkflowService:
    """Executes workflow definitions by sending tasks to agents via Kafka."""

    def __init__(self, kafka_bootstrap: str = "localhost:9092") -> None:
        self.kafka_bootstrap = kafka_bootstrap
        self.orchestrator = WorkflowOrchestrator()

    async def run(
        self,
        workflow: WorkflowDefinition,
        initial_payload: dict | None = None,
        timeout: float = 30.0,
    ) -> WorkflowSession:
        session = self.orchestrator.start(workflow, initial_payload)
        client = TaskClient(bootstrap_servers=self.kafka_bootstrap)
        await client.start()

        try:
            payload = initial_payload or {}
            while session.current_step is not None:
                step_id = session.current_step
                env = self.orchestrator.build_task_envelope(session, step_id, payload)
                reply = await client.send(
                    agent=env.target.agent,
                    capability=env.target.capability,
                    payload=env.payload,
                    source=f"orchestrator:{session.id}",
                    timeout=timeout,
                )
                self.orchestrator.record_reply(
                    session.id,
                    step_id,
                    env.correlation_id,
                    reply.status.value,
                    reply.payload,
                    reply.error,
                )
                if reply.status.value != "completed":
                    return self.orchestrator.fail(session.id, reply.error or "step failed")
                payload = reply.payload
                session = self.orchestrator.advance(session.id)
            return session
        except Exception as exc:
            return self.orchestrator.fail(session.id, str(exc))
        finally:
            await client.stop()
