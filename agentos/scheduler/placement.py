"""Bin-packing pod placement onto virtual nodes."""

from __future__ import annotations

import uuid

from agentos.registry.models import AgentManifest
from agentos.scheduler.models import Node, NodeStatus, Pod, PodState


class InsufficientCapacityError(RuntimeError):
    pass


def parse_memory_mib(memory: str) -> int:
    if memory.endswith("Gi"):
        return int(float(memory[:-2]) * 1024)
    if memory.endswith("Mi"):
        return int(memory[:-2])
    raise ValueError(f"Unsupported memory format: {memory!r}")


def parse_cpu(cpu: str) -> float:
    return float(cpu)


class Scheduler:
    """Places agent pods onto virtual nodes using first-fit bin packing."""

    def __init__(self, nodes: list[Node] | None = None) -> None:
        self._nodes: dict[str, Node] = {}
        self._pods: dict[str, Pod] = {}
        if nodes:
            for node in nodes:
                self._nodes[node.id] = node

    def add_node(self, node: Node) -> None:
        self._nodes[node.id] = node

    def remove_node(self, node_id: str) -> list[Pod]:
        """Mark node unavailable and return pods that were running on it."""
        node = self._nodes.get(node_id)
        if node is None:
            return []
        node.status = NodeStatus.UNAVAILABLE
        affected = [p for p in self._pods.values() if p.node_id == node_id and p.state == PodState.RUNNING]
        for pod in affected:
            pod.state = PodState.PENDING
            pod.node_id = None
            node.release(pod.cpu, pod.memory_mib)
        return affected

    def schedule_pod(
        self,
        manifest: AgentManifest,
        deployment_id: str,
    ) -> Pod:
        cpu = parse_cpu(manifest.spec.resources.cpu)
        memory_mib = parse_memory_mib(manifest.spec.resources.memory)

        pod = Pod(
            id=f"pod_{uuid.uuid4().hex[:8]}",
            agent_name=manifest.metadata.name,
            agent_version=manifest.metadata.version,
            deployment_id=deployment_id,
            cpu=cpu,
            memory_mib=memory_mib,
        )

        node = self._find_node(cpu, memory_mib)
        if node is None:
            raise InsufficientCapacityError(
                f"No node with capacity for cpu={cpu}, memory={memory_mib}Mi"
            )

        node.allocate(cpu, memory_mib)
        pod.node_id = node.id
        pod.state = PodState.RUNNING
        self._pods[pod.id] = pod
        return pod

    def stop_pod(self, pod_id: str) -> Pod:
        pod = self._pods.get(pod_id)
        if pod is None:
            raise KeyError(f"Pod {pod_id} not found")
        if pod.node_id and pod.state == PodState.RUNNING:
            node = self._nodes[pod.node_id]
            node.release(pod.cpu, pod.memory_mib)
        pod.state = PodState.STOPPED
        return pod

    def _find_node(self, cpu: float, memory_mib: int) -> Node | None:
        candidates = sorted(
            [n for n in self._nodes.values() if n.status.value == "ready"],
            key=lambda n: (n.used_cpu + n.used_memory_mib),
        )
        for node in candidates:
            if node.can_fit(cpu, memory_mib):
                return node
        return None

    @property
    def pods(self) -> list[Pod]:
        return list(self._pods.values())

    @property
    def nodes(self) -> list[Node]:
        return list(self._nodes.values())

    def get_pod(self, pod_id: str) -> Pod:
        if pod_id not in self._pods:
            raise KeyError(f"Pod {pod_id} not found")
        return self._pods[pod_id]
