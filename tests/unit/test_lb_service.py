"""Tests for load balancer service."""

from __future__ import annotations

from agentos.loadbalancer.service import LoadBalancerService
from agentos.registry.resource_registry import ReplicaRecord, ResourceRegistry


def test_round_robin():
    reg = ResourceRegistry()
    for i in range(3):
        reg.add_replica(
            ReplicaRecord(id=f"r{i}", instance_id="prod", service_name="main", node_id="n1")
        )
    lb = LoadBalancerService(reg)
    picks = [lb.select_replica("prod", "main").id for _ in range(6)]
    assert picks[0] == picks[3]
    assert len(set(picks)) == 3


def test_least_loaded():
    reg = ResourceRegistry()
    reg.add_replica(ReplicaRecord(id="r1", instance_id="prod", service_name="main", node_id="n1", in_flight=5))
    reg.add_replica(ReplicaRecord(id="r2", instance_id="prod", service_name="main", node_id="n1", in_flight=1))
    lb = LoadBalancerService(reg)
    pick = lb.select_replica("prod", "main", strategy="least_loaded")
    assert pick.id == "r2"


def test_sticky():
    reg = ResourceRegistry()
    for i in range(4):
        reg.add_replica(
            ReplicaRecord(id=f"r{i}", instance_id="prod", service_name="main", node_id="n1")
        )
    lb = LoadBalancerService(reg)
    a = lb.select_replica("prod", "main", strategy="sticky", correlation_id="sess-abc")
    b = lb.select_replica("prod", "main", strategy="sticky", correlation_id="sess-abc")
    assert a.id == b.id
