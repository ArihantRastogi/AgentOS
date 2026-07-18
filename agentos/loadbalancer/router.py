"""Load balancing across agent replicas via consumer-group routing."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class RoutingPolicy(str, Enum):
    ROUND_ROBIN = "round_robin"
    LEAST_LOADED = "least_loaded"


class Replica(BaseModel):
    pod_id: str
    agent_name: str
    deployment_id: str
    healthy: bool = True
    in_flight: int = 0


class LoadBalancer:
    """Tracks replicas and selects the next one for a task."""

    def __init__(self, policy: RoutingPolicy = RoutingPolicy.ROUND_ROBIN) -> None:
        self.policy = policy
        self._replicas: dict[str, Replica] = {}
        self._round_robin_index: dict[str, int] = {}

    def register_replica(self, replica: Replica) -> None:
        self._replicas[replica.pod_id] = replica
        key = self._agent_key(replica.agent_name, replica.deployment_id)
        self._round_robin_index.setdefault(key, 0)

    def deregister_replica(self, pod_id: str) -> None:
        self._replicas.pop(pod_id, None)

    def mark_unhealthy(self, pod_id: str) -> None:
        if pod_id in self._replicas:
            self._replicas[pod_id].healthy = False

    def mark_healthy(self, pod_id: str) -> None:
        if pod_id in self._replicas:
            self._replicas[pod_id].healthy = True

    def select_replica(self, agent_name: str, deployment_id: str) -> Replica | None:
        healthy = [
            r for r in self._replicas.values()
            if r.agent_name == agent_name
            and r.deployment_id == deployment_id
            and r.healthy
        ]
        if not healthy:
            return None

        if self.policy == RoutingPolicy.LEAST_LOADED:
            return min(healthy, key=lambda r: r.in_flight)

        key = self._agent_key(agent_name, deployment_id)
        idx = self._round_robin_index.get(key, 0) % len(healthy)
        self._round_robin_index[key] = idx + 1
        return healthy[idx]

    def record_dispatch(self, pod_id: str) -> None:
        if pod_id in self._replicas:
            self._replicas[pod_id].in_flight += 1

    def record_complete(self, pod_id: str) -> None:
        if pod_id in self._replicas:
            self._replicas[pod_id].in_flight = max(0, self._replicas[pod_id].in_flight - 1)

    def healthy_replicas(self, agent_name: str, deployment_id: str) -> list[Replica]:
        return [
            r for r in self._replicas.values()
            if r.agent_name == agent_name
            and r.deployment_id == deployment_id
            and r.healthy
        ]

    @staticmethod
    def _agent_key(agent_name: str, deployment_id: str) -> str:
        return f"{agent_name}:{deployment_id}"

    @property
    def replica_count(self) -> int:
        return len(self._replicas)
