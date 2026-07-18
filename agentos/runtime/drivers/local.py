"""Local in-process driver — workloads are virtual replicas for LB/scheduler."""

from __future__ import annotations

from agentos.registry.resource_registry import ResourceNodeRecord
from agentos.runtime.drivers.base import HealthStatus, RuntimeDriver, WorkloadHandle, WorkloadSpec


class LocalDriver:
    """No-op driver for in-process execution; replicas tracked in registry only."""

    async def setup(self, node: ResourceNodeRecord) -> None:
        node.status = node.status  # no-op marker

    async def start_workload(self, node: ResourceNodeRecord, spec: WorkloadSpec) -> WorkloadHandle:
        return WorkloadHandle(replica_id=spec.replica_id, node_id=node.id)

    async def stop_workload(self, node: ResourceNodeRecord, handle: WorkloadHandle) -> None:
        return None

    async def health_check(self, node: ResourceNodeRecord, handle: WorkloadHandle) -> HealthStatus:
        return HealthStatus.HEALTHY
