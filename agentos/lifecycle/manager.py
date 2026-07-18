"""Deployment lifecycle management — desired vs actual state reconciliation."""

from __future__ import annotations

import uuid
from enum import Enum

from pydantic import BaseModel, Field

from agentos.registry.store import AgentRegistry
from agentos.scheduler.models import Node, Pod, PodState, ResourceCapacity
from agentos.scheduler.placement import InsufficientCapacityError, Scheduler


class DeploymentStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SCALING = "scaling"
    STOPPED = "stopped"
    FAILED = "failed"


class DeploymentSpec(BaseModel):
    agent_name: str
    agent_version: str
    replicas: int = 1
    config: dict = Field(default_factory=dict)


class DeploymentState(BaseModel):
    id: str
    spec: DeploymentSpec
    status: DeploymentStatus = DeploymentStatus.PENDING
    pods: list[str] = Field(default_factory=list)
    last_error: str | None = None


class LifecycleManager:
    """Reconciles desired deployment state with running pods."""

    def __init__(
        self,
        registry: AgentRegistry,
        scheduler: Scheduler | None = None,
        docker_runtime=None,
    ) -> None:
        self.registry = registry
        self.scheduler = scheduler or Scheduler()
        self.docker = docker_runtime
        self._deployments: dict[str, DeploymentState] = {}

    def ensure_nodes(self, count: int = 3, cpu: float = 4.0, memory_mib: int = 8192) -> None:
        per_node_cpu = cpu / count
        per_node_mem = memory_mib // count
        for i in range(count):
            node_id = f"node-{i + 1}"
            if node_id not in {n.id for n in self.scheduler.nodes}:
                self.scheduler.add_node(Node(
                    id=node_id,
                    capacity=ResourceCapacity(cpu=per_node_cpu, memory_mib=per_node_mem),
                ))

    def deploy(self, spec: DeploymentSpec) -> DeploymentState:
        record = self.registry.get(spec.agent_name, spec.agent_version)
        deployment_id = f"dep_{uuid.uuid4().hex[:8]}"
        state = DeploymentState(id=deployment_id, spec=spec)
        manifest = record.manifest
        capability = manifest.spec.capabilities[0].name

        try:
            for _ in range(spec.replicas):
                pod = self.scheduler.schedule_pod(manifest, deployment_id)
                if self.docker and self.docker.available:
                    container_id = self.docker.start_pod(
                        pod_id=pod.id,
                        image=manifest.spec.image,
                        agent_name=manifest.metadata.name,
                        capability=capability,
                        deployment_id=deployment_id,
                        env_vars=spec.config,
                    )
                    pod.container_id = container_id
                state.pods.append(pod.id)
            state.status = DeploymentStatus.RUNNING
        except InsufficientCapacityError as exc:
            state.status = DeploymentStatus.FAILED
            state.last_error = str(exc)
        except Exception as exc:
            state.status = DeploymentStatus.FAILED
            state.last_error = str(exc)

        self._deployments[deployment_id] = state
        return state

    def scale(self, deployment_id: str, replicas: int) -> DeploymentState:
        state = self._get(deployment_id)
        if replicas < 0:
            raise ValueError("replicas must be >= 0")

        current = len(state.pods)
        record = self.registry.get(state.spec.agent_name, state.spec.agent_version)
        manifest = record.manifest
        capability = manifest.spec.capabilities[0].name
        state.status = DeploymentStatus.SCALING
        state.spec.replicas = replicas

        if replicas > current:
            try:
                for _ in range(replicas - current):
                    pod = self.scheduler.schedule_pod(manifest, deployment_id)
                    if self.docker and self.docker.available:
                        pod.container_id = self.docker.start_pod(
                            pod_id=pod.id,
                            image=manifest.spec.image,
                            agent_name=manifest.metadata.name,
                            capability=capability,
                            deployment_id=deployment_id,
                            env_vars=state.spec.config,
                        )
                    state.pods.append(pod.id)
                state.status = DeploymentStatus.RUNNING
                state.last_error = None
            except InsufficientCapacityError as exc:
                state.status = DeploymentStatus.FAILED
                state.last_error = str(exc)
            except Exception as exc:
                state.status = DeploymentStatus.FAILED
                state.last_error = str(exc)
        elif replicas < current:
            to_remove = state.pods[replicas:]
            state.pods = state.pods[:replicas]
            for pod_id in to_remove:
                if self.docker:
                    self.docker.stop_pod(pod_id)
                self.scheduler.stop_pod(pod_id)
            state.status = DeploymentStatus.RUNNING

        return state

    def stop(self, deployment_id: str) -> DeploymentState:
        state = self._get(deployment_id)
        for pod_id in list(state.pods):
            if self.docker:
                self.docker.stop_pod(pod_id)
            self.scheduler.stop_pod(pod_id)
        state.pods.clear()
        state.status = DeploymentStatus.STOPPED
        return state

    def get(self, deployment_id: str) -> DeploymentState:
        return self._get(deployment_id)

    def list_deployments(self) -> list[DeploymentState]:
        return list(self._deployments.values())

    def running_pods(self, deployment_id: str) -> list[Pod]:
        state = self._get(deployment_id)
        pods = []
        for pod_id in state.pods:
            try:
                pod = self.scheduler.get_pod(pod_id)
                if pod.state == PodState.RUNNING:
                    if self.docker and pod.container_id:
                        if not self.docker.is_healthy(pod_id):
                            pod.state = PodState.UNHEALTHY
                            continue
                    pods.append(pod)
            except KeyError:
                continue
        return pods

    def _get(self, deployment_id: str) -> DeploymentState:
        if deployment_id not in self._deployments:
            raise KeyError(f"Deployment {deployment_id} not found")
        return self._deployments[deployment_id]
