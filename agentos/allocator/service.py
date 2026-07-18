"""Service resource allocator — automatic replica count within min/max."""

from __future__ import annotations

from agentos.allocator.strategies import get_strategy
from agentos.platform.lifecycle import ResourceLifecycle
from agentos.registry.resource_registry import ResourceRegistry


class ResourceAllocator:
    def __init__(self, registry: ResourceRegistry, lifecycle: ResourceLifecycle) -> None:
        self.registry = registry
        self.lifecycle = lifecycle

    async def reconcile_instance(self, instance_id: str) -> dict[str, int]:
        results: dict[str, int] = {}
        for service in self.registry.list_services(instance_id):
            strategy = get_strategy(service.scaling.strategy)
            desired = strategy.evaluate(service, self.registry)
            desired = max(service.scaling.min, min(service.scaling.max, desired))
            await self.lifecycle.reconcile(instance_id, service.name, desired)
            results[service.name] = desired
        return results

    async def reconcile_all(self) -> dict[str, dict[str, int]]:
        out: dict[str, dict[str, int]] = {}
        for inst in self.registry.list_instances():
            if inst.status.value == "running":
                out[inst.id] = await self.reconcile_instance(inst.id)
        return out
