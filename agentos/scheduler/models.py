"""Virtual node and pod models for the scheduler."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class PodState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    UNHEALTHY = "unhealthy"
    STOPPED = "stopped"


class NodeStatus(str, Enum):
    READY = "ready"
    FULL = "full"
    UNAVAILABLE = "unavailable"


class ResourceCapacity(BaseModel):
    cpu: float
    memory_mib: int


class Node(BaseModel):
    id: str
    capacity: ResourceCapacity
    used_cpu: float = 0.0
    used_memory_mib: int = 0
    status: NodeStatus = NodeStatus.READY

    @property
    def available_cpu(self) -> float:
        return self.capacity.cpu - self.used_cpu

    @property
    def available_memory_mib(self) -> int:
        return self.capacity.memory_mib - self.used_memory_mib

    def can_fit(self, cpu: float, memory_mib: int) -> bool:
        return self.available_cpu >= cpu and self.available_memory_mib >= memory_mib

    def allocate(self, cpu: float, memory_mib: int) -> None:
        if not self.can_fit(cpu, memory_mib):
            raise ValueError(f"Node {self.id} cannot fit cpu={cpu}, memory={memory_mib}Mi")
        self.used_cpu += cpu
        self.used_memory_mib += memory_mib
        if self.available_cpu <= 0 or self.available_memory_mib <= 0:
            self.status = NodeStatus.FULL

    def release(self, cpu: float, memory_mib: int) -> None:
        self.used_cpu = max(0.0, self.used_cpu - cpu)
        self.used_memory_mib = max(0, self.used_memory_mib - memory_mib)
        if self.status == NodeStatus.FULL and self.can_fit(0.01, 1):
            self.status = NodeStatus.READY


class Pod(BaseModel):
    id: str
    agent_name: str
    agent_version: str
    deployment_id: str
    node_id: str | None = None
    cpu: float
    memory_mib: int
    state: PodState = PodState.PENDING
    container_id: str | None = None
