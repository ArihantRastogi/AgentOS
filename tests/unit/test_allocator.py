"""Tests for scaling strategies."""

from __future__ import annotations

from agentos.apps.models import ScalingSpec, ScalingStrategy, ServiceKind
from agentos.allocator.strategies import IdleScaleDownStrategy, StaticStrategy, ThresholdStrategy
from agentos.registry.resource_registry import ReplicaRecord, ResourceRegistry, ServiceRecord


def test_static_strategy():
    svc = ServiceRecord(
        instance_id="prod",
        name="main",
        kind=ServiceKind.ORCHESTRATOR,
        scaling=ScalingSpec(min=1, max=3, initial=2, strategy=ScalingStrategy.STATIC),
    )
    reg = ResourceRegistry()
    assert StaticStrategy().evaluate(svc, reg) == 2


def test_threshold_scale_up():
    svc = ServiceRecord(
        instance_id="prod",
        name="main",
        kind=ServiceKind.SERVICE,
        scaling=ScalingSpec(min=1, max=5, initial=1, strategy=ScalingStrategy.THRESHOLD),
    )
    reg = ResourceRegistry()
    reg.add_replica(ReplicaRecord(id="r1", instance_id="prod", service_name="main", node_id="n1", in_flight=5))
    desired = ThresholdStrategy(threshold=2.0).evaluate(svc, reg)
    assert desired == 2


def test_idle_scale_down():
    svc = ServiceRecord(
        instance_id="prod",
        name="tool",
        kind=ServiceKind.TOOL,
        scaling=ScalingSpec(min=1, max=5, initial=3, strategy=ScalingStrategy.IDLE_SCALE_DOWN),
    )
    reg = ResourceRegistry()
    for i in range(3):
        reg.add_replica(
            ReplicaRecord(id=f"r{i}", instance_id="prod", service_name="tool", node_id="n1", in_flight=0)
        )
    desired = IdleScaleDownStrategy().evaluate(svc, reg)
    assert desired == 2
