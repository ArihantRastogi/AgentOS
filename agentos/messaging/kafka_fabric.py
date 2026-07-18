"""Async Kafka producer/consumer helpers for the messaging fabric."""

from __future__ import annotations

import asyncio
import logging
from typing import Callable, Awaitable

from agentos.messaging.envelope import MessageEnvelope, ReplyEnvelope
from agentos.messaging.topics import REPLIES_TOPIC

logger = logging.getLogger(__name__)


class KafkaFabric:
    """Thin wrapper around aiokafka for publish/consume with AgentOS envelopes."""

    def __init__(self, bootstrap_servers: str = "localhost:9092") -> None:
        self.bootstrap_servers = bootstrap_servers
        self._producer = None
        self._consumers: dict[str, object] = {}
        self._pending_replies: dict[str, asyncio.Future] = {}

    async def start_producer(self) -> None:
        from aiokafka import AIOKafkaProducer

        self._producer = AIOKafkaProducer(
            bootstrap_servers=self.bootstrap_servers,
            value_serializer=lambda v: v,
        )
        await self._producer.start()

    async def stop_producer(self) -> None:
        if self._producer:
            await self._producer.stop()
            self._producer = None

    async def publish_task(self, envelope: MessageEnvelope) -> None:
        if self._producer is None:
            raise RuntimeError("Producer not started")
        topic = envelope.task_topic()
        await self._producer.send_and_wait(topic, envelope.to_kafka_value())
        logger.info("Published task %s → %s", envelope.message_id, topic)

    async def publish_reply(self, reply: ReplyEnvelope) -> None:
        if self._producer is None:
            raise RuntimeError("Producer not started")
        await self._producer.send_and_wait(REPLIES_TOPIC, reply.to_kafka_value())
        logger.info("Published reply %s (corr=%s)", reply.message_id, reply.correlation_id)

    async def wait_for_reply(
        self,
        correlation_id: str,
        timeout: float = 30.0,
    ) -> ReplyEnvelope:
        loop = asyncio.get_event_loop()
        future: asyncio.Future = loop.create_future()
        self._pending_replies[correlation_id] = future
        try:
            return await asyncio.wait_for(future, timeout=timeout)
        finally:
            self._pending_replies.pop(correlation_id, None)

    def resolve_reply(self, reply: ReplyEnvelope) -> None:
        future = self._pending_replies.get(reply.correlation_id)
        if future and not future.done():
            future.set_result(reply)

    async def consume_tasks(
        self,
        topic: str,
        group_id: str,
        handler: Callable[[MessageEnvelope], Awaitable[ReplyEnvelope]],
    ) -> None:
        from aiokafka import AIOKafkaConsumer

        consumer = AIOKafkaConsumer(
            topic,
            bootstrap_servers=self.bootstrap_servers,
            group_id=group_id,
            value_deserializer=lambda v: v,
            auto_offset_reset="earliest",
        )
        await consumer.start()
        self._consumers[topic] = consumer
        try:
            async for msg in consumer:
                envelope = MessageEnvelope.from_kafka_value(msg.value)
                reply = await handler(envelope)
                await self.publish_reply(reply)
        finally:
            await consumer.stop()

    async def consume_replies(self) -> None:
        from aiokafka import AIOKafkaConsumer

        consumer = AIOKafkaConsumer(
            REPLIES_TOPIC,
            bootstrap_servers=self.bootstrap_servers,
            group_id="agentos-orchestrator-replies",
            value_deserializer=lambda v: v,
            auto_offset_reset="earliest",
        )
        await consumer.start()
        try:
            async for msg in consumer:
                reply = ReplyEnvelope.from_kafka_value(msg.value)
                self.resolve_reply(reply)
        finally:
            await consumer.stop()
