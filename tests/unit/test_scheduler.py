"""Unit tests for scheduler and pod placement."""

import pytest

from agentos.registry.models import AgentCapability, AgentManifest, AgentMetadata, AgentSpec, ResourceRequirements
from agentos.scheduler.models import Node, NodeStatus, PodState, ResourceCapacity
from agentos.scheduler.placement import InsufficientCapacityError, Scheduler, parse_cpu, parse_memory_mib


def test_parse_resources():
    assert parse_cpu("0.5") == 0.5
    assert parse_memory_mib("256Mi") == 256
    assert parse_memory_mib("1Gi") == 1024


def test_schedule_pod(scheduler, sample_manifest):
    pod = scheduler.schedule_pod(sample_manifest, "dep_001")
    assert pod.state == PodState.RUNNING
    assert pod.node_id is not None


def test_insufficient_capacity():
    s = Scheduler()
    s.add_node(Node(id="tiny", capacity=ResourceCapacity(cpu=0.1, memory_mib=64)))
    manifest = AgentManifest(
        metadata=AgentMetadata(name="big", version="1.0.0"),
        spec=AgentSpec(
            capabilities=[AgentCapability(name="run")],
            resources=ResourceRequirements(cpu="2.0", memory="4096Mi"),
            image="big:1.0.0",
        ),
    )
    with pytest.raises(InsufficientCapacityError):
        s.schedule_pod(manifest, "dep_001")


def test_stop_pod(scheduler, sample_manifest):
    pod = scheduler.schedule_pod(sample_manifest, "dep_001")
    stopped = scheduler.stop_pod(pod.id)
    assert stopped.state == PodState.STOPPED


def test_node_becomes_full():
    node = Node(id="n1", capacity=ResourceCapacity(cpu=1.0, memory_mib=512))
    node.allocate(1.0, 512)
    assert node.status == NodeStatus.FULL


def test_remove_node_reschedules(scheduler, sample_manifest):
    pod = scheduler.schedule_pod(sample_manifest, "dep_001")
    node_id = pod.node_id
    affected = scheduler.remove_node(node_id)
    assert len(affected) == 1
    assert affected[0].state == PodState.PENDING
