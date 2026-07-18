"""Additional coverage for lifecycle docker health checks."""

from unittest.mock import MagicMock

from agentos.lifecycle.manager import DeploymentSpec, LifecycleManager
from agentos.registry.models import AgentCapability, AgentManifest, AgentMetadata, AgentSpec
from agentos.registry.store import AgentRegistry
from agentos.scheduler.models import Node, ResourceCapacity
from agentos.scheduler.placement import Scheduler


def test_running_pods_excludes_unhealthy():
    reg = AgentRegistry()
    reg.register(AgentManifest(
        metadata=AgentMetadata(name="echo", version="1.0.0"),
        spec=AgentSpec(
            capabilities=[AgentCapability(name="echo")],
            image="agentos-echo:1.0.0",
        ),
    ))
    sched = Scheduler()
    sched.add_node(Node(id="node-1", capacity=ResourceCapacity(cpu=4.0, memory_mib=8192)))
    docker = MagicMock()
    docker.available = True
    docker.start_pod.return_value = "cid_1"
    docker.is_healthy.return_value = False
    mgr = LifecycleManager(reg, sched, docker_runtime=docker)
    state = mgr.deploy(DeploymentSpec(agent_name="echo", agent_version="1.0.0", replicas=1))
    assert mgr.running_pods(state.id) == []


def test_deploy_docker_failure_sets_failed():
    reg = AgentRegistry()
    reg.register(AgentManifest(
        metadata=AgentMetadata(name="echo", version="1.0.0"),
        spec=AgentSpec(
            capabilities=[AgentCapability(name="echo")],
            image="agentos-echo:1.0.0",
        ),
    ))
    sched = Scheduler()
    sched.add_node(Node(id="node-1", capacity=ResourceCapacity(cpu=4.0, memory_mib=8192)))
    docker = MagicMock()
    docker.available = True
    docker.start_pod.side_effect = RuntimeError("docker boom")
    mgr = LifecycleManager(reg, sched, docker_runtime=docker)
    state = mgr.deploy(DeploymentSpec(agent_name="echo", agent_version="1.0.0", replicas=1))
    assert state.status.value == "failed"
    assert "docker boom" in state.last_error
