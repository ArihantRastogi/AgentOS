"""Unit tests for agent runtime."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from agentos.agent_runtime.runner import load_handlers, run_agent
from agentos.messaging.envelope import MessageEnvelope, MessageStatus, MessageTarget


def test_load_handlers(tmp_path):
    handlers_file = tmp_path / "handlers.py"
    handlers_file.write_text("""
from typing import Any, Awaitable, Callable
HANDLERS = {}
async def hello(payload): return {"ok": True}
HANDLERS["hello"] = hello
""")
    import importlib.util
    spec = importlib.util.spec_from_file_location("test_handlers", handlers_file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert "hello" in mod.HANDLERS


@pytest.mark.asyncio
async def test_run_agent_with_mock_kafka(tmp_path):
    handlers_file = tmp_path / "handlers.py"
    handlers_file.write_text("""
HANDLERS = {}
async def echo(payload): return {"message": payload.get("message", "")}
HANDLERS["echo"] = echo
""")

    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("dyn_handlers", handlers_file)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["dyn_handlers"] = mod
    spec.loader.exec_module(mod)

    captured_handler = None

    async def fake_consume(topic, group, handler):
        nonlocal captured_handler
        captured_handler = handler
        env = MessageEnvelope(
            source="test",
            target=MessageTarget(agent="echo", capability="echo"),
            payload={"message": "ping"},
        )
        reply = await handler(env)
        assert reply.status == MessageStatus.COMPLETED
        await asyncio.sleep(0)  # yield

    with patch("agentos.agent_runtime.runner.KafkaFabric") as MockFabric:
        instance = MockFabric.return_value
        instance.start_producer = AsyncMock()
        instance.stop_producer = AsyncMock()
        instance.consume_tasks = fake_consume

        await run_agent("echo", "echo", "dyn_handlers", kafka_bootstrap="localhost:9092")

    assert captured_handler is not None
