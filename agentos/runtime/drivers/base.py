"""Runtime driver protocol and workload specs."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

from agentos.registry.resource_registry import ResourceNodeRecord


class HealthStatus(str, Enum):
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"


@dataclass
class WorkloadSpec:
    replica_id: str
    instance_id: str
    service_name: str
    capability: str
    cpu: float = 0.25
    memory_mib: int = 128
    env: dict[str, str] = field(default_factory=dict)


@dataclass
class WorkloadHandle:
    replica_id: str
    node_id: str
    driver_data: dict[str, Any] = field(default_factory=dict)


class RuntimeDriver(Protocol):
    async def setup(self, node: ResourceNodeRecord) -> None: ...
    async def start_workload(self, node: ResourceNodeRecord, spec: WorkloadSpec) -> WorkloadHandle: ...
    async def stop_workload(self, node: ResourceNodeRecord, handle: WorkloadHandle) -> None: ...
    async def health_check(self, node: ResourceNodeRecord, handle: WorkloadHandle) -> HealthStatus: ...
