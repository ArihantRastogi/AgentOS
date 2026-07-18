"""Integration tests for multi-component platform flows."""

from agentos.lifecycle.manager import DeploymentSpec, LifecycleManager
from agentos.loadbalancer.router import LoadBalancer, Replica, RoutingPolicy
from agentos.registry.models import AgentCapability, AgentManifest, AgentMetadata, AgentSpec
from agentos.registry.store import AgentRegistry
from agentos.scheduler.models import Node, ResourceCapacity
from agentos.scheduler.placement import Scheduler


def _register_echo(reg: AgentRegistry) -> None:
    reg.register(AgentManifest(
        metadata=AgentMetadata(name="echo", version="1.0.0"),
        spec=AgentSpec(
            capabilities=[AgentCapability(name="echo")],
            image="echo:1.0.0",
        ),
    ))


def test_deploy_three_replicas_load_balanced():
    """Deploy 3 replicas and verify round-robin distributes across all pods."""
    reg = AgentRegistry()
    _register_echo(reg)
    sched = Scheduler()
    for i in range(3):
        sched.add_node(Node(
            id=f"node-{i + 1}",
            capacity=ResourceCapacity(cpu=4.0, memory_mib=8192),
        ))
    lifecycle = LifecycleManager(reg, sched)
    state = lifecycle.deploy(DeploymentSpec(agent_name="echo", agent_version="1.0.0", replicas=3))
    assert len(state.pods) == 3

    lb = LoadBalancer(policy=RoutingPolicy.ROUND_ROBIN)
    for pod_id in state.pods:
        lb.register_replica(Replica(
            pod_id=pod_id,
            agent_name="echo",
            deployment_id=state.id,
        ))

    selected = [lb.select_replica("echo", state.id).pod_id for _ in range(9)]
    for pod_id in state.pods:
        assert selected.count(pod_id) == 3


def test_scale_and_rebalance():
    reg = AgentRegistry()
    _register_echo(reg)
    sched = Scheduler()
    sched.add_node(Node(id="node-1", capacity=ResourceCapacity(cpu=8.0, memory_mib=16384)))
    lifecycle = LifecycleManager(reg, sched)

    state = lifecycle.deploy(DeploymentSpec(agent_name="echo", agent_version="1.0.0", replicas=1))
    scaled = lifecycle.scale(state.id, 4)
    assert len(scaled.pods) == 4

    lb = LoadBalancer()
    for pod_id in scaled.pods:
        lb.register_replica(Replica(pod_id=pod_id, agent_name="echo", deployment_id=scaled.id))
    assert len(lb.healthy_replicas("echo", scaled.id)) == 4


def test_unhealthy_replica_excluded_from_pool():
    reg = AgentRegistry()
    _register_echo(reg)
    sched = Scheduler()
    sched.add_node(Node(id="node-1", capacity=ResourceCapacity(cpu=4.0, memory_mib=8192)))
    lifecycle = LifecycleManager(reg, sched)
    state = lifecycle.deploy(DeploymentSpec(agent_name="echo", agent_version="1.0.0", replicas=2))

    lb = LoadBalancer()
    for pod_id in state.pods:
        lb.register_replica(Replica(pod_id=pod_id, agent_name="echo", deployment_id=state.id))
    lb.mark_unhealthy(state.pods[0])

    healthy = lb.healthy_replicas("echo", state.id)
    assert len(healthy) == 1
    assert healthy[0].pod_id == state.pods[1]
