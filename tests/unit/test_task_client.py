"""Unit tests for TaskClient."""

from unittest.mock import AsyncMock, patch

import pytest

from agentos.messaging.envelope import MessageStatus, MessageTarget, ReplyEnvelope
from agentos.messaging.task_client import TaskClient


@pytest.mark.asyncio
async def test_send_and_receive():
    client = TaskClient(bootstrap_servers="localhost:9092")
    expected = ReplyEnvelope.success("corr_1", "echo", {"message": "hi"})

    with patch.object(client.fabric, "start_producer", new_callable=AsyncMock):
        with patch.object(client.fabric, "stop_producer", new_callable=AsyncMock):
            with patch.object(client.fabric, "publish_task", new_callable=AsyncMock):
                with patch.object(client.fabric, "consume_replies", new_callable=AsyncMock):
                    with patch.object(
                        client.fabric,
                        "wait_for_reply",
                        new_callable=AsyncMock,
                        return_value=expected,
                    ):
                        await client.start()
                        reply = await client.send("echo", "echo", {"message": "hi"})
                        await client.stop()

    assert reply.status == MessageStatus.COMPLETED
    assert reply.payload["message"] == "hi"


@pytest.mark.asyncio
async def test_send_or_raise_on_failure():
    client = TaskClient()
    fail = ReplyEnvelope.failure("corr_1", "echo", "boom")

    with patch.object(client.fabric, "start_producer", new_callable=AsyncMock):
        with patch.object(client.fabric, "stop_producer", new_callable=AsyncMock):
            with patch.object(client.fabric, "publish_task", new_callable=AsyncMock):
                with patch.object(client.fabric, "consume_replies", new_callable=AsyncMock):
                    with patch.object(
                        client.fabric,
                        "wait_for_reply",
                        new_callable=AsyncMock,
                        return_value=fail,
                    ):
                        await client.start()
                        with pytest.raises(RuntimeError, match="boom"):
                            await client.send_or_raise("echo", "echo", {})
                        await client.stop()
