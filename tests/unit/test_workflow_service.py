"""Unit tests for WorkflowService."""

from unittest.mock import AsyncMock, patch

import pytest

from agentos.messaging.envelope import MessageStatus, ReplyEnvelope
from agentos.orchestrator.models import WorkflowDefinition, WorkflowStatus, WorkflowStep
from agentos.orchestrator.service import WorkflowService


@pytest.mark.asyncio
async def test_run_two_step_pipeline():
    service = WorkflowService(kafka_bootstrap="localhost:9092")
    workflow = WorkflowDefinition(
        name="test",
        entry_step="upper",
        steps=[
            WorkflowStep(id="upper", agent="upper", capability="uppercase"),
            WorkflowStep(id="echo", agent="echo", capability="echo"),
        ],
    )

    replies = [
        ReplyEnvelope.success("c1", "upper", {"text": "HELLO"}),
        ReplyEnvelope.success("c2", "echo", {"message": "HELLO"}),
    ]
    call_count = 0

    async def mock_send(*args, **kwargs):
        nonlocal call_count
        reply = replies[call_count]
        call_count += 1
        return reply

    with patch("agentos.orchestrator.service.TaskClient") as MockClient:
        instance = MockClient.return_value
        instance.start = AsyncMock()
        instance.stop = AsyncMock()
        instance.send = mock_send

        session = await service.run(workflow, initial_payload={"text": "hello"})

    assert session.status == WorkflowStatus.COMPLETED
    assert "upper" in session.results
    assert "echo" in session.results


@pytest.mark.asyncio
async def test_run_fails_on_step_error():
    service = WorkflowService()
    workflow = WorkflowDefinition(
        name="test",
        entry_step="step1",
        steps=[WorkflowStep(id="step1", agent="echo", capability="echo")],
    )

    with patch("agentos.orchestrator.service.TaskClient") as MockClient:
        instance = MockClient.return_value
        instance.start = AsyncMock()
        instance.stop = AsyncMock()
        instance.send = AsyncMock(
            return_value=ReplyEnvelope.failure("c1", "echo", "handler error")
        )
        session = await service.run(workflow, initial_payload={"message": "x"})

    assert session.status == WorkflowStatus.FAILED
