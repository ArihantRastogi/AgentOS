"""Unit tests for KafkaFabric with mocked aiokafka."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agentos.messaging.envelope import MessageEnvelope, MessageStatus, MessageTarget, ReplyEnvelope
from agentos.messaging.kafka_fabric import KafkaFabric


@pytest.fixture
def fabric():
    return KafkaFabric(bootstrap_servers="localhost:9092")


@pytest.mark.asyncio
async def test_publish_task(fabric):
    mock_producer = AsyncMock()
    mock_producer.send_and_wait = AsyncMock()
    fabric._producer = mock_producer

    env = MessageEnvelope(
        source="test",
        target=MessageTarget(agent="echo", capability="echo"),
        payload={"message": "hi"},
    )
    await fabric.publish_task(env)
    mock_producer.send_and_wait.assert_called_once()
    topic, value = mock_producer.send_and_wait.call_args[0]
    assert topic == "agentos.tasks.echo.echo"


@pytest.mark.asyncio
async def test_publish_reply(fabric):
    mock_producer = AsyncMock()
    mock_producer.send_and_wait = AsyncMock()
    fabric._producer = mock_producer

    reply = ReplyEnvelope.success("corr_1", "echo", {"ok": True})
    await fabric.publish_reply(reply)
    mock_producer.send_and_wait.assert_called_once()


@pytest.mark.asyncio
async def test_publish_without_producer_raises(fabric):
    env = MessageEnvelope(
        source="test",
        target=MessageTarget(agent="echo", capability="echo"),
    )
    with pytest.raises(RuntimeError, match="Producer not started"):
        await fabric.publish_task(env)


@pytest.mark.asyncio
async def test_wait_for_reply_resolved(fabric):
    reply = ReplyEnvelope.success("corr_abc", "echo", {"done": True})

    async def resolve_later():
        await asyncio.sleep(0.01)
        fabric.resolve_reply(reply)

    task = asyncio.create_task(resolve_later())
    result = await fabric.wait_for_reply("corr_abc", timeout=1.0)
    await task
    assert result.status == MessageStatus.COMPLETED


def test_resolve_reply_no_pending(fabric):
    reply = ReplyEnvelope.success("corr_missing", "echo", {})
    fabric.resolve_reply(reply)  # should not raise


@pytest.mark.asyncio
async def test_start_and_stop_producer(fabric):
    with patch("aiokafka.AIOKafkaProducer") as MockProducer:
        instance = AsyncMock()
        MockProducer.return_value = instance
        await fabric.start_producer()
        instance.start.assert_called_once()
        await fabric.stop_producer()
        instance.stop.assert_called_once()
