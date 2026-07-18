"""Resource lifecycle — start/stop workloads on nodes."""

from __future__ import annotations

import uuid

from agentos.registry.resource_registry import ReplicaRecord, ResourceRegistry, ServiceRecord
from agentos.runtime.drivers.base import WorkloadSpec
from agentos.runtime.drivers.registry import DriverRegistry


class InsufficientCapacityError(RuntimeError):
    pass


class ResourceLifecycle:
    def __init__(self, registry: ResourceRegistry, drivers: DriverRegistry) -> None:
        self.registry = registry
        self.drivers = drivers

    def _pick_node(self, cpu: float, memory_mib: int) -> str:
        for node in self.registry.list_nodes(ready_only=True):
            if (
                node.used_cpu + cpu <= node.capacity_cpu
                and node.used_memory_mib + memory_mib <= node.capacity_memory_mib
            ):
                return node.id
        raise InsufficientCapacityError("No node with sufficient capacity")

    async def start_replica(self, instance_id: str, service: ServiceRecord) -> ReplicaRecord:
        node_id = self._pick_node(service.cpu, service.memory_mib)
        node = self.registry.get_node(node_id)
        replica_id = f"rep_{uuid.uuid4().hex[:8]}"
        cap = service.scaling  # placeholder; capability from first cap in service - use service name
        spec = WorkloadSpec(
            replica_id=replica_id,
            instance_id=instance_id,
            service_name=service.name,
            capability=service.name,
            cpu=service.cpu,
            memory_mib=service.memory_mib,
        )
        driver = self.drivers.get(node.access.type)
        handle = await driver.start_workload(node, spec)
        self.registry.allocate_node(node_id, service.cpu, service.memory_mib)
        replica = ReplicaRecord(
            id=replica_id,
            instance_id=instance_id,
            service_name=service.name,
            node_id=node_id,
            workload_handle=handle.replica_id,
        )
        self.registry.add_replica(replica)
        return replica

    async def stop_replica(self, replica_id: str) -> None:
        replica = self.registry.get_replica(replica_id)
        service = self.registry.get_service(replica.instance_id, replica.service_name)
        node = self.registry.get_node(replica.node_id)
        driver = self.drivers.get(node.access.type)
        from agentos.runtime.drivers.base import WorkloadHandle

        await driver.stop_workload(node, WorkloadHandle(replica_id=replica.id, node_id=node.id))
        self.registry.release_node(node.id, service.cpu, service.memory_mib)
        self.registry.remove_replica(replica_id)

    async def reconcile(self, instance_id: str, service_name: str, desired: int) -> int:
        service = self.registry.get_service(instance_id, service_name)
        current = self.registry.list_replicas(instance_id, service_name)
        actual = len(current)
        if desired > actual:
            for _ in range(desired - actual):
                await self.start_replica(instance_id, service)
        elif desired < actual:
            for rep in current[desired:]:
                await self.stop_replica(rep.id)
        service.desired = desired
        return desired
