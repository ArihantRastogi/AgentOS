"""Unit tests for load balancer."""

from agentos.loadbalancer.router import LoadBalancer, Replica, RoutingPolicy


def _replica(pod_id: str, agent: str = "echo", dep: str = "dep_1", healthy: bool = True, in_flight: int = 0):
    return Replica(
        pod_id=pod_id,
        agent_name=agent,
        deployment_id=dep,
        healthy=healthy,
        in_flight=in_flight,
    )


def test_round_robin_distributes():
    lb = LoadBalancer(policy=RoutingPolicy.ROUND_ROBIN)
    lb.register_replica(_replica("pod-1"))
    lb.register_replica(_replica("pod-2"))
    lb.register_replica(_replica("pod-3"))

    selected = [lb.select_replica("echo", "dep_1").pod_id for _ in range(6)]
    assert selected.count("pod-1") == 2
    assert selected.count("pod-2") == 2
    assert selected.count("pod-3") == 2


def test_least_loaded():
    lb = LoadBalancer(policy=RoutingPolicy.LEAST_LOADED)
    lb.register_replica(_replica("pod-1", in_flight=5))
    lb.register_replica(_replica("pod-2", in_flight=1))
    assert lb.select_replica("echo", "dep_1").pod_id == "pod-2"


def test_unhealthy_excluded():
    lb = LoadBalancer()
    lb.register_replica(_replica("pod-1", healthy=False))
    lb.register_replica(_replica("pod-2"))
    assert lb.select_replica("echo", "dep_1").pod_id == "pod-2"


def test_no_healthy_replicas():
    lb = LoadBalancer()
    lb.register_replica(_replica("pod-1", healthy=False))
    assert lb.select_replica("echo", "dep_1") is None


def test_in_flight_tracking():
    lb = LoadBalancer()
    lb.register_replica(_replica("pod-1"))
    lb.record_dispatch("pod-1")
    assert lb._replicas["pod-1"].in_flight == 1
    lb.record_complete("pod-1")
    assert lb._replicas["pod-1"].in_flight == 0
