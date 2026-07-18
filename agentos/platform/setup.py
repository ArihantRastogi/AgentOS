"""Resource setup — onboard nodes into the fleet."""

from __future__ import annotations

import uuid

from agentos.registry.resource_registry import (
    AccessType,
    NodeAccessSpec,
    ResourceNodeRecord,
    ResourceNodeStatus,
    ResourceRegistry,
)
from agentos.runtime.drivers.registry import DriverRegistry


class ResourceSetup:
    def __init__(self, registry: ResourceRegistry, drivers: DriverRegistry) -> None:
        self.registry = registry
        self.drivers = drivers

    def add_local_node(self, name: str = "local", cpu: float = 4.0, memory_mib: int = 8192) -> ResourceNodeRecord:
        node_id = name if name != "local" else "node-local"
        if any(n.id == node_id for n in self.registry.list_nodes()):
            return self.registry.get_node(node_id)
        node = ResourceNodeRecord(
            id=node_id,
            name=name,
            capacity_cpu=cpu,
            capacity_memory_mib=memory_mib,
            access=NodeAccessSpec(type=AccessType.LOCAL, host="localhost"),
            status=ResourceNodeStatus.PENDING,
        )
        self.registry.register_node(node)
        return node

    async def setup_node(self, node_id: str) -> ResourceNodeRecord:
        node = self.registry.get_node(node_id)
        driver = self.drivers.get(node.access.type)
        await driver.setup(node)
        node.status = ResourceNodeStatus.READY
        return node

    def add_node(
        self,
        name: str,
        cpu: float,
        memory_mib: int,
        access_type: AccessType = AccessType.LOCAL,
        host: str = "localhost",
    ) -> ResourceNodeRecord:
        node_id = f"node-{uuid.uuid4().hex[:8]}"
        node = ResourceNodeRecord(
            id=node_id,
            name=name,
            capacity_cpu=cpu,
            capacity_memory_mib=memory_mib,
            access=NodeAccessSpec(type=access_type, host=host),
            status=ResourceNodeStatus.PENDING,
        )
        self.registry.register_node(node)
        return node
