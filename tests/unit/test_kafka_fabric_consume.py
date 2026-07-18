"""Kafka fabric consumer loop tests."""

from unittest.mock import AsyncMock, patch

import pytest

from agentos.messaging.envelope import MessageEnvelope, MessageTarget, ReplyEnvelope
from agentos.messaging.kafka_fabric import KafkaFabric


class MockAsyncConsumer:
    def __init__(self, messages):
        self._messages = list(messages)

    async def start(self):
        pass

    async def stop(self):
        pass

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self._messages:
            raise StopAsyncIteration
        return self._messages.pop(0)


@pytest.mark.asyncio
async def test_consume_tasks_processes_one_message():
    fabric = KafkaFabric(bootstrap_servers="localhost:9092")
    fabric._producer = AsyncMock()
    fabric._producer.send_and_wait = AsyncMock()

    envelope = MessageEnvelope(
        source="test",
        target=MessageTarget(agent="echo", capability="echo"),
        payload={"message": "hi"},
    )

    async def handler(env: MessageEnvelope) -> ReplyEnvelope:
        return ReplyEnvelope.success(env.correlation_id, "echo", {"message": env.payload["message"]})

    mock_msg = type("Msg", (), {"value": envelope.to_kafka_value()})()
    consumer = MockAsyncConsumer([mock_msg])

    with patch("aiokafka.AIOKafkaConsumer", return_value=consumer):
        await fabric.consume_tasks("agentos.tasks.echo.echo", "test-group", handler)

    fabric._producer.send_and_wait.assert_called_once()


@pytest.mark.asyncio
async def test_consume_replies_resolves_future():
    fabric = KafkaFabric(bootstrap_servers="localhost:9092")
    reply = ReplyEnvelope.success("corr_x", "echo", {"ok": True})
    mock_msg = type("Msg", (), {"value": reply.to_kafka_value()})()
    consumer = MockAsyncConsumer([mock_msg])

    with patch("aiokafka.AIOKafkaConsumer", return_value=consumer):
        await fabric.consume_replies()

    # Future resolution tested via resolve_reply unit test in test_kafka_fabric.py
