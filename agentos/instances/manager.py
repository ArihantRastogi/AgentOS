"""Manual AppInstance spawn/stop."""

from __future__ import annotations

from pathlib import Path

from agentos.apps.models import ServiceKind
from agentos.platform.dispatch import LocalDispatcher
from agentos.platform.lifecycle import ResourceLifecycle
from agentos.registry.resource_registry import (
    AppInstanceStatus,
    ResourceRegistry,
    RouteRecord,
    ServiceRecord,
)
from agentos_sdk.runtime import load_handlers_from_dir


class InstanceManager:
    def __init__(
        self,
        registry: ResourceRegistry,
        lifecycle: ResourceLifecycle,
        dispatcher: LocalDispatcher,
    ) -> None:
        self.registry = registry
        self.lifecycle = lifecycle
        self.dispatcher = dispatcher

    async def spawn(self, app_name: str, app_version: str, label: str) -> dict:
        app_record = self.registry.get_app(app_name, app_version)
        app = app_record.definition
        instance = self.registry.create_instance(app_name, app_version, label)

        services: list[ServiceRecord] = []
        for unit in app.spec.all_units():
            profile = app.spec.resources.get(unit.kind.value, None)
            cpu = 0.25
            mem = 128
            if profile:
                cpu = float(profile.cpu) if profile.cpu else 0.25
                mem_str = profile.memory.replace("Mi", "").replace("Gi", "000")
                try:
                    mem = int(float(mem_str))
                except ValueError:
                    mem = 128
            services.append(
                ServiceRecord(
                    instance_id=instance.id,
                    name=unit.name,
                    kind=unit.kind,
                    scaling=unit.scaling,
                    load_balancing=unit.load_balancing,
                    desired=unit.scaling.initial,
                    cpu=cpu,
                    memory_mib=mem,
                )
            )
        self.registry.set_services(instance.id, services)

        routes = [
            RouteRecord(
                instance_id=instance.id,
                path=r.path,
                method=r.method,
                orchestrator=r.orchestrator,
                capability=r.capability,
            )
            for r in app.gateway_routes()
        ]
        self.registry.set_routes(instance.id, routes)

        bundle = Path(app_record.bundle_path)
        handlers = load_handlers_from_dir(bundle)
        self.dispatcher.register_instance(instance.id, handlers)

        for svc in services:
            await self.lifecycle.reconcile(instance.id, svc.name, svc.scaling.initial)

        self.registry.set_instance_status(instance.id, AppInstanceStatus.RUNNING)
        return {
            "instance_id": instance.id,
            "label": instance.label,
            "app": app.full_name,
            "status": AppInstanceStatus.RUNNING.value,
            "routes": [f"/instances/{instance.id}{r.path}" for r in routes],
        }

    async def stop(self, instance_id: str) -> dict:
        instance = self.registry.get_instance(instance_id)
        for rep in list(self.registry.list_replicas(instance_id)):
            await self.lifecycle.stop_replica(rep.id)
        self.dispatcher.unregister_instance(instance_id)
        self.registry.set_instance_status(instance_id, AppInstanceStatus.STOPPED)
        self.registry.delete_instance(instance_id)
        return {"instance_id": instance_id, "status": "stopped"}

    def list_instances(self) -> list[dict]:
        return [
            {
                "id": i.id,
                "label": i.label,
                "app": f"{i.app_name}:{i.app_version}",
                "status": i.status.value,
            }
            for i in self.registry.list_instances()
        ]
