"""Unit tests for workflow orchestrator."""

from agentos.orchestrator.models import WorkflowDefinition, WorkflowStatus, WorkflowStep
from agentos.orchestrator.runner import WorkflowOrchestrator


def test_start_workflow():
    orch = WorkflowOrchestrator()
    wf = WorkflowDefinition(
        name="pipeline",
        entry_step="step1",
        steps=[
            WorkflowStep(id="step1", agent="upper", capability="uppercase"),
            WorkflowStep(id="step2", agent="echo", capability="echo"),
        ],
    )
    session = orch.start(wf, initial_payload={"text": "hello"})
    assert session.status == WorkflowStatus.RUNNING
    assert session.current_step == "step1"


def test_build_task_envelope():
    orch = WorkflowOrchestrator()
    wf = WorkflowDefinition(
        name="pipeline",
        entry_step="step1",
        steps=[WorkflowStep(id="step1", agent="echo", capability="echo")],
    )
    session = orch.start(wf)
    env = orch.build_task_envelope(session, "step1", {"message": "hi"})
    assert env.target.agent == "echo"
    assert env.task_topic() == "agentos.tasks.echo.echo"


def test_advance_and_complete():
    orch = WorkflowOrchestrator()
    wf = WorkflowDefinition(
        name="pipeline",
        entry_step="step1",
        steps=[
            WorkflowStep(id="step1", agent="a", capability="cap1"),
            WorkflowStep(id="step2", agent="b", capability="cap2"),
        ],
    )
    session = orch.start(wf)
    orch.record_reply(session.id, "step1", "corr_1", "completed", {"ok": True})
    session = orch.advance(session.id)
    assert session.current_step == "step2"
    orch.record_reply(session.id, "step2", "corr_2", "completed", {"done": True})
    session = orch.advance(session.id)
    assert session.status == WorkflowStatus.COMPLETED


def test_fail_workflow():
    orch = WorkflowOrchestrator()
    wf = WorkflowDefinition(
        name="pipeline",
        entry_step="step1",
        steps=[WorkflowStep(id="step1", agent="a", capability="cap1")],
    )
    session = orch.start(wf)
    session = orch.fail(session.id, "timeout")
    assert session.status == WorkflowStatus.FAILED
    assert "timeout" in session.errors
