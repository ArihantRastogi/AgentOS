"""Unit tests for lifecycle manager."""

import pytest

from agentos.lifecycle.manager import DeploymentSpec, DeploymentStatus, LifecycleManager
from agentos.registry.models import AgentCapability, AgentManifest, AgentMetadata, AgentSpec
from agentos.registry.store import AgentRegistry
from agentos.scheduler.models import Node, ResourceCapacity
from agentos.scheduler.placement import Scheduler


@pytest.fixture
def lifecycle():
    reg = AgentRegistry()
    reg.register(AgentManifest(
        metadata=AgentMetadata(name="echo", version="1.0.0"),
        spec=AgentSpec(
            capabilities=[AgentCapability(name="echo")],
            image="echo:1.0.0",
        ),
    ))
    sched = Scheduler()
    sched.add_node(Node(id="node-1", capacity=ResourceCapacity(cpu=4.0, memory_mib=8192)))
    mgr = LifecycleManager(reg, sched)
    return mgr


def test_deploy(lifecycle):
    state = lifecycle.deploy(DeploymentSpec(agent_name="echo", agent_version="1.0.0", replicas=2))
    assert state.status == DeploymentStatus.RUNNING
    assert len(state.pods) == 2


def test_scale_up(lifecycle):
    state = lifecycle.deploy(DeploymentSpec(agent_name="echo", agent_version="1.0.0", replicas=1))
    scaled = lifecycle.scale(state.id, 3)
    assert scaled.status == DeploymentStatus.RUNNING
    assert len(scaled.pods) == 3


def test_scale_down(lifecycle):
    state = lifecycle.deploy(DeploymentSpec(agent_name="echo", agent_version="1.0.0", replicas=3))
    scaled = lifecycle.scale(state.id, 1)
    assert len(scaled.pods) == 1


def test_stop(lifecycle):
    state = lifecycle.deploy(DeploymentSpec(agent_name="echo", agent_version="1.0.0", replicas=2))
    stopped = lifecycle.stop(state.id)
    assert stopped.status == DeploymentStatus.STOPPED
    assert len(stopped.pods) == 0


def test_deploy_unknown_agent(lifecycle):
    with pytest.raises(Exception):
        lifecycle.deploy(DeploymentSpec(agent_name="missing", agent_version="1.0.0"))
