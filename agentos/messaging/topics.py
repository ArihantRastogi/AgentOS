"""Kafka topic naming conventions."""

from __future__ import annotations

TASK_PREFIX = "agentos.tasks"
REPLIES_TOPIC = "agentos.replies"
DLQ_TOPIC = "agentos.dlq"
LIFECYCLE_TOPIC = "agentos.control.lifecycle"
REGISTRY_TOPIC = "agentos.control.registry"


def task_topic(agent: str, capability: str) -> str:
    return f"{TASK_PREFIX}.{agent}.{capability}"


def consumer_group(agent: str, deployment_id: str) -> str:
    return f"agentos.{agent}.{deployment_id}"
