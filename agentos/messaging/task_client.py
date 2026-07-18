"""High-level task client — publish a task and wait for reply."""

from __future__ import annotations

import asyncio

from agentos.messaging.envelope import MessageEnvelope, MessageStatus, MessageTarget, ReplyEnvelope
from agentos.messaging.kafka_fabric import KafkaFabric


class TaskClient:
    """Send tasks to agents via Kafka and await replies."""

    def __init__(self, bootstrap_servers: str = "localhost:9092") -> None:
        self.fabric = KafkaFabric(bootstrap_servers=bootstrap_servers)
        self._reply_task: asyncio.Task | None = None

    async def start(self) -> None:
        await self.fabric.start_producer()
        self._reply_task = asyncio.create_task(self.fabric.consume_replies())

    async def stop(self) -> None:
        if self._reply_task:
            self._reply_task.cancel()
            try:
                await self._reply_task
            except asyncio.CancelledError:
                pass
        await self.fabric.stop_producer()

    async def send(
        self,
        agent: str,
        capability: str,
        payload: dict,
        source: str = "task-client",
        timeout: float = 30.0,
    ) -> ReplyEnvelope:
        envelope = MessageEnvelope(
            source=source,
            target=MessageTarget(agent=agent, capability=capability),
            payload=payload,
        )
        wait_task = asyncio.create_task(
            self.fabric.wait_for_reply(envelope.correlation_id, timeout=timeout)
        )
        await self.fabric.publish_task(envelope)
        return await wait_task

    async def send_or_raise(
        self,
        agent: str,
        capability: str,
        payload: dict,
        **kwargs,
    ) -> dict:
        reply = await self.send(agent, capability, payload, **kwargs)
        if reply.status != MessageStatus.COMPLETED:
            raise RuntimeError(reply.error or f"Task failed: {reply.status}")
        return reply.payload
