"""Unified resource registry — apps, instances, services, nodes, replicas."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field

from agentos.apps.models import AppDefinition, LoadBalancingSpec, ScalingSpec, ServiceKind


class AppInstanceStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    STOPPED = "stopped"


class ResourceNodeStatus(str, Enum):
    PENDING = "pending"
    READY = "ready"
    UNAVAILABLE = "unavailable"


class AccessType(str, Enum):
    LOCAL = "local_docker"
    SSH = "ssh"


class NodeAccessSpec(BaseModel):
    type: AccessType = AccessType.LOCAL
    host: str = "localhost"
    port: int = 22
    user: str = ""


class ResourceNodeRecord(BaseModel):
    id: str
    name: str
    capacity_cpu: float = 4.0
    capacity_memory_mib: int = 8192
    used_cpu: float = 0.0
    used_memory_mib: int = 0
    access: NodeAccessSpec = Field(default_factory=NodeAccessSpec)
    status: ResourceNodeStatus = ResourceNodeStatus.READY
    labels: list[str] = Field(default_factory=list)


class AppDefinitionRecord(BaseModel):
    definition: AppDefinition
    bundle_path: str
    registered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AppInstanceRecord(BaseModel):
    id: str
    label: str
    app_name: str
    app_version: str
    status: AppInstanceStatus = AppInstanceStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ServiceRecord(BaseModel):
    instance_id: str
    name: str
    kind: ServiceKind
    scaling: ScalingSpec
    load_balancing: LoadBalancingSpec = Field(default_factory=LoadBalancingSpec)
    desired: int = 0
    cpu: float = 0.25
    memory_mib: int = 128


class ReplicaRecord(BaseModel):
    id: str
    instance_id: str
    service_name: str
    node_id: str
    healthy: bool = True
    in_flight: int = 0
    workload_handle: str = ""


class RouteRecord(BaseModel):
    instance_id: str
    path: str
    method: str
    orchestrator: str
    capability: str


class DuplicateAppError(ValueError):
    pass


class AppNotFoundError(KeyError):
    pass


class InstanceNotFoundError(KeyError):
    pass


class ResourceRegistry:
    """Central store for all platform resources."""

    def __init__(self) -> None:
        self._apps: dict[str, AppDefinitionRecord] = {}
        self._instances: dict[str, AppInstanceRecord] = {}
        self._services: dict[str, list[ServiceRecord]] = {}  # instance_id -> services
        self._replicas: dict[str, ReplicaRecord] = {}
        self._nodes: dict[str, ResourceNodeRecord] = {}
        self._routes: dict[str, list[RouteRecord]] = {}

    @staticmethod
    def _app_key(name: str, version: str) -> str:
        return f"{name}:{version}"

    # --- Apps ---

    def register_app(self, definition: AppDefinition, bundle_path: str) -> AppDefinitionRecord:
        key = self._app_key(definition.metadata.name, definition.metadata.version)
        if key in self._apps:
            raise DuplicateAppError(f"App {key} already registered")
        record = AppDefinitionRecord(definition=definition, bundle_path=bundle_path)
        self._apps[key] = record
        return record

    def get_app(self, name: str, version: str) -> AppDefinitionRecord:
        key = self._app_key(name, version)
        if key not in self._apps:
            raise AppNotFoundError(f"App {key} not found")
        return self._apps[key]

    def list_apps(self) -> list[AppDefinitionRecord]:
        return list(self._apps.values())

    # --- Instances ---

    def create_instance(self, app_name: str, app_version: str, label: str) -> AppInstanceRecord:
        self.get_app(app_name, app_version)
        instance_id = label or f"inst_{uuid.uuid4().hex[:8]}"
        if instance_id in self._instances:
            raise ValueError(f"Instance {instance_id} already exists")
        record = AppInstanceRecord(
            id=instance_id,
            label=label,
            app_name=app_name,
            app_version=app_version,
        )
        self._instances[instance_id] = record
        return record

    def get_instance(self, instance_id: str) -> AppInstanceRecord:
        if instance_id not in self._instances:
            raise InstanceNotFoundError(f"Instance {instance_id} not found")
        return self._instances[instance_id]

    def list_instances(self) -> list[AppInstanceRecord]:
        return list(self._instances.values())

    def delete_instance(self, instance_id: str) -> None:
        if instance_id not in self._instances:
            raise InstanceNotFoundError(f"Instance {instance_id} not found")
        del self._instances[instance_id]
        self._services.pop(instance_id, None)
        self._routes.pop(instance_id, None)
        to_remove = [rid for rid, r in self._replicas.items() if r.instance_id == instance_id]
        for rid in to_remove:
            del self._replicas[rid]

    def set_instance_status(self, instance_id: str, status: AppInstanceStatus) -> None:
        self.get_instance(instance_id).status = status

    # --- Services ---

    def set_services(self, instance_id: str, services: list[ServiceRecord]) -> None:
        self._services[instance_id] = services

    def list_services(self, instance_id: str) -> list[ServiceRecord]:
        return list(self._services.get(instance_id, []))

    def get_service(self, instance_id: str, name: str) -> ServiceRecord:
        for svc in self.list_services(instance_id):
            if svc.name == name:
                return svc
        raise KeyError(f"Service {name} not found in instance {instance_id}")

    # --- Replicas ---

    def add_replica(self, replica: ReplicaRecord) -> None:
        self._replicas[replica.id] = replica

    def remove_replica(self, replica_id: str) -> None:
        self._replicas.pop(replica_id, None)

    def list_replicas(
        self,
        instance_id: str,
        service_name: str | None = None,
        healthy_only: bool = False,
    ) -> list[ReplicaRecord]:
        reps = [r for r in self._replicas.values() if r.instance_id == instance_id]
        if service_name:
            reps = [r for r in reps if r.service_name == service_name]
        if healthy_only:
            reps = [r for r in reps if r.healthy]
        return reps

    def get_replica(self, replica_id: str) -> ReplicaRecord:
        if replica_id not in self._replicas:
            raise KeyError(f"Replica {replica_id} not found")
        return self._replicas[replica_id]

    def record_dispatch(self, replica_id: str) -> None:
        if replica_id in self._replicas:
            self._replicas[replica_id].in_flight += 1

    def record_complete(self, replica_id: str) -> None:
        if replica_id in self._replicas:
            self._replicas[replica_id].in_flight = max(0, self._replicas[replica_id].in_flight - 1)

    # --- Nodes ---

    def register_node(self, node: ResourceNodeRecord) -> None:
        self._nodes[node.id] = node

    def get_node(self, node_id: str) -> ResourceNodeRecord:
        if node_id not in self._nodes:
            raise KeyError(f"Node {node_id} not found")
        return self._nodes[node_id]

    def list_nodes(self, ready_only: bool = False) -> list[ResourceNodeRecord]:
        nodes = list(self._nodes.values())
        if ready_only:
            nodes = [n for n in nodes if n.status == ResourceNodeStatus.READY]
        return nodes

    def allocate_node(self, node_id: str, cpu: float, memory_mib: int) -> None:
        node = self.get_node(node_id)
        node.used_cpu += cpu
        node.used_memory_mib += memory_mib

    def release_node(self, node_id: str, cpu: float, memory_mib: int) -> None:
        node = self.get_node(node_id)
        node.used_cpu = max(0.0, node.used_cpu - cpu)
        node.used_memory_mib = max(0, node.used_memory_mib - memory_mib)

    # --- Routes ---

    def set_routes(self, instance_id: str, routes: list[RouteRecord]) -> None:
        self._routes[instance_id] = routes

    def list_routes(self, instance_id: str) -> list[RouteRecord]:
        return list(self._routes.get(instance_id, []))

    def find_route(self, instance_id: str, path: str, method: str) -> RouteRecord | None:
        for route in self.list_routes(instance_id):
            if route.path == path and route.method.upper() == method.upper():
                return route
        return None
