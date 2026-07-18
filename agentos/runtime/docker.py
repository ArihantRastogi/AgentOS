"""Docker SDK runtime for starting and stopping agent pods."""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)


class DockerNotAvailableError(RuntimeError):
    pass


class DockerRuntime:
    """Manages agent containers via the Docker SDK."""

    def __init__(self, network: str = "agentos", kafka_bootstrap: str = "redpanda:9092") -> None:
        self.network = network
        self.kafka_bootstrap = kafka_bootstrap
        self._client = None
        self._containers: dict[str, str] = {}  # pod_id -> container_id

    @property
    def client(self):
        if self._client is None:
            from agentos.runtime.containers import configure_container_env

            configure_container_env()
            try:
                import docker
                self._client = docker.from_env()
                self._client.ping()
            except Exception as exc:
                raise DockerNotAvailableError(str(exc)) from exc
        return self._client

    @property
    def available(self) -> bool:
        try:
            self.client.ping()
            return True
        except Exception:
            return False

    def start_pod(
        self,
        pod_id: str,
        image: str,
        agent_name: str,
        capability: str,
        deployment_id: str,
        env_vars: dict[str, str] | None = None,
    ) -> str:
        env = {
            "AGENT_NAME": agent_name,
            "AGENT_CAPABILITY": capability,
            "KAFKA_BOOTSTRAP": self.kafka_bootstrap,
            "CONSUMER_GROUP": f"agentos.{agent_name}.{deployment_id}",
            "POD_ID": pod_id,
        }
        if env_vars:
            env.update(env_vars)

        logger.info("Starting container for pod %s (image=%s)", pod_id, image)
        container = self.client.containers.run(
            image,
            detach=True,
            environment=env,
            network=self.network,
            name=f"agentos-{pod_id}",
            remove=False,
        )
        self._containers[pod_id] = container.id
        return container.id

    def stop_pod(self, pod_id: str) -> None:
        container_id = self._containers.pop(pod_id, None)
        if not container_id:
            return
        try:
            container = self.client.containers.get(container_id)
            container.stop(timeout=5)
            container.remove()
            logger.info("Stopped container for pod %s", pod_id)
        except Exception as exc:
            logger.warning("Failed to stop pod %s: %s", pod_id, exc)

    def is_healthy(self, pod_id: str) -> bool:
        container_id = self._containers.get(pod_id)
        if not container_id:
            return False
        try:
            container = self.client.containers.get(container_id)
            return container.status == "running"
        except Exception:
            return False

    def list_running(self) -> list[dict[str, Any]]:
        result = []
        for pod_id, cid in self._containers.items():
            try:
                c = self.client.containers.get(cid)
                result.append({"pod_id": pod_id, "container_id": cid, "status": c.status})
            except Exception:
                result.append({"pod_id": pod_id, "container_id": cid, "status": "unknown"})
        return result
