"""Registry-backed load balancer with pluggable strategies."""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass

from agentos.registry.resource_registry import ReplicaRecord, ResourceRegistry


@dataclass
class RouteContext:
    instance_id: str
    service_name: str
    correlation_id: str = ""


class LoadBalancerService:
    def __init__(self, registry: ResourceRegistry) -> None:
        self.registry = registry
        self._round_robin_index: dict[str, int] = {}

    def select_replica(
        self,
        instance_id: str,
        service_name: str,
        strategy: str = "round_robin",
        weights: dict[str, float] | None = None,
        correlation_id: str = "",
    ) -> ReplicaRecord | None:
        replicas = self.registry.list_replicas(instance_id, service_name, healthy_only=True)
        if not replicas:
            return None
        ctx = RouteContext(instance_id, service_name, correlation_id)
        if strategy == "least_loaded":
            return min(replicas, key=lambda r: r.in_flight)
        if strategy == "random":
            return random.choice(replicas)
        if strategy == "weighted" and weights:
            return self._weighted(replicas, weights)
        if strategy == "sticky" and correlation_id:
            return self._sticky(replicas, correlation_id)
        if strategy == "capability_affinity":
            return min(replicas, key=lambda r: r.in_flight)
        return self._round_robin(instance_id, service_name, replicas)

    def _round_robin(self, instance_id: str, service_name: str, replicas: list[ReplicaRecord]) -> ReplicaRecord:
        key = f"{instance_id}:{service_name}"
        idx = self._round_robin_index.get(key, 0) % len(replicas)
        self._round_robin_index[key] = idx + 1
        return replicas[idx]

    @staticmethod
    def _weighted(replicas: list[ReplicaRecord], weights: dict[str, float]) -> ReplicaRecord:
        total = sum(weights.get(r.id, weights.get("", 1.0)) for r in replicas)
        pick = random.uniform(0, total)
        cumulative = 0.0
        for r in replicas:
            cumulative += weights.get(r.id, weights.get("", 1.0))
            if pick <= cumulative:
                return r
        return replicas[-1]

    @staticmethod
    def _sticky(replicas: list[ReplicaRecord], correlation_id: str) -> ReplicaRecord:
        h = int(hashlib.md5(correlation_id.encode()).hexdigest(), 16)
        return replicas[h % len(replicas)]
