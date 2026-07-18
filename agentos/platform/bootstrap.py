"""Bootstrap the AgentOS platform with all services wired together."""

from __future__ import annotations

from pathlib import Path

from agentos.allocator.service import ResourceAllocator
from agentos.gateway.service import GatewayService
from agentos.instances.manager import InstanceManager
from agentos.loadbalancer.service import LoadBalancerService
from agentos.platform.dispatch import LocalDispatcher
from agentos.platform.lifecycle import ResourceLifecycle
from agentos.platform.packaging import PackagingService
from agentos.platform.setup import ResourceSetup
from agentos.registry.resource_registry import ResourceRegistry
from agentos.runtime.drivers.registry import DriverRegistry


class Platform:
    def __init__(self, storage_root: Path | None = None) -> None:
        self.registry = ResourceRegistry()
        self.drivers = DriverRegistry()
        self.setup = ResourceSetup(self.registry, self.drivers)
        self.lifecycle = ResourceLifecycle(self.registry, self.drivers)
        self.dispatcher = LocalDispatcher()
        self.packaging = PackagingService(self.registry, storage_root)
        self.instances = InstanceManager(self.registry, self.lifecycle, self.dispatcher)
        self.allocator = ResourceAllocator(self.registry, self.lifecycle)
        self.load_balancer = LoadBalancerService(self.registry)
        self.gateway = GatewayService(self.registry, self.dispatcher, self.load_balancer)

    async def ensure_local_node(self) -> None:
        node = self.setup.add_local_node()
        await self.setup.setup_node(node.id)

    async def load_app_dir(self, path: Path) -> dict:
        record = self.packaging.load_from_dir(path)
        return {"name": record.definition.metadata.name, "version": record.definition.metadata.version}
