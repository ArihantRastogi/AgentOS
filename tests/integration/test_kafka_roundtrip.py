"""Kafka round-trip integration test — requires Redpanda on localhost:9092."""

from __future__ import annotations

import asyncio
import socket

import pytest

from agentos.messaging.envelope import MessageEnvelope, MessageTarget, ReplyEnvelope
from agentos.messaging.kafka_fabric import KafkaFabric
from agentos.messaging.task_client import TaskClient
from agentos.messaging.topics import task_topic


def _kafka_available(host: str = "localhost", port: int = 9092) -> bool:
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


pytestmark = pytest.mark.integration


@pytest.mark.skipif(not _kafka_available(), reason="Kafka not available on localhost:9092")
@pytest.mark.asyncio
async def test_task_client_roundtrip_with_inline_handler():
    """Publish a task and handle it inline to verify Kafka envelope round-trip."""
    bootstrap = "localhost:9092"
    agent, capability = "test-echo", "echo"
    topic = task_topic(agent, capability)
    group = "agentos.test.integration"

    fabric = KafkaFabric(bootstrap_servers=bootstrap)
    await fabric.start_producer()

    async def handler(envelope: MessageEnvelope) -> ReplyEnvelope:
        return ReplyEnvelope.success(
            envelope.correlation_id,
            source=agent,
            payload={"message": envelope.payload.get("message", "")},
        )

    consumer_task = asyncio.create_task(fabric.consume_tasks(topic, group, handler))

    # Allow consumer to join group
    await asyncio.sleep(2)

    client = TaskClient(bootstrap_servers=bootstrap)
    await client.start()
    try:
        reply = await client.send(agent, capability, {"message": "kafka-works"}, timeout=15.0)
        assert reply.payload["message"] == "kafka-works"
    finally:
        await client.stop()
        consumer_task.cancel()
        try:
            await consumer_task
        except asyncio.CancelledError:
            pass
        await fabric.stop_producer()
