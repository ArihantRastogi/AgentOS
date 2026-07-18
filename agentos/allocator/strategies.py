"""Scaling strategy plugins."""

from __future__ import annotations

from typing import Protocol

from agentos.apps.models import ScalingStrategy
from agentos.registry.resource_registry import ResourceRegistry, ServiceRecord


class ScalingStrategyPlugin(Protocol):
    def evaluate(self, service: ServiceRecord, registry: ResourceRegistry) -> int: ...


class StaticStrategy:
    def evaluate(self, service: ServiceRecord, registry: ResourceRegistry) -> int:
        return service.scaling.initial


class ThresholdStrategy:
    def __init__(self, threshold: float = 2.0) -> None:
        self.threshold = threshold

    def evaluate(self, service: ServiceRecord, registry: ResourceRegistry) -> int:
        replicas = registry.list_replicas(service.instance_id, service.name, healthy_only=True)
        if not replicas:
            return service.scaling.initial
        avg_in_flight = sum(r.in_flight for r in replicas) / len(replicas)
        desired = len(replicas)
        if avg_in_flight > self.threshold and desired < service.scaling.max:
            desired += 1
        elif avg_in_flight == 0 and desired > service.scaling.min:
            desired -= 1
        return max(service.scaling.min, min(service.scaling.max, desired))


class RequestRateStrategy:
    def evaluate(self, service: ServiceRecord, registry: ResourceRegistry) -> int:
        replicas = registry.list_replicas(service.instance_id, service.name, healthy_only=True)
        total_in_flight = sum(r.in_flight for r in replicas)
        per_replica = max(1, total_in_flight // max(1, len(replicas)))
        desired = max(service.scaling.min, min(service.scaling.max, per_replica + 1))
        return desired


class IdleScaleDownStrategy:
    def evaluate(self, service: ServiceRecord, registry: ResourceRegistry) -> int:
        replicas = registry.list_replicas(service.instance_id, service.name, healthy_only=True)
        if not replicas:
            return service.scaling.min
        if all(r.in_flight == 0 for r in replicas) and len(replicas) > service.scaling.min:
            return len(replicas) - 1
        if any(r.in_flight > 1 for r in replicas) and len(replicas) < service.scaling.max:
            return len(replicas) + 1
        return len(replicas)


def get_strategy(name: ScalingStrategy) -> ScalingStrategyPlugin:
    return {
        ScalingStrategy.STATIC: StaticStrategy(),
        ScalingStrategy.THRESHOLD: ThresholdStrategy(),
        ScalingStrategy.REQUEST_RATE: RequestRateStrategy(),
        ScalingStrategy.IDLE_SCALE_DOWN: IdleScaleDownStrategy(),
    }[name]
