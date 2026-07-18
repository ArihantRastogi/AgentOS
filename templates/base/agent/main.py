"""Agent entrypoint — Kafka consumer loop wired to capability handlers."""

from __future__ import annotations

import asyncio
import logging
import os
import signal

from agentos.messaging.envelope import MessageEnvelope, ReplyEnvelope
from agentos.messaging.kafka_fabric import KafkaFabric
from agentos.messaging.topics import task_topic

from agent.handlers import HANDLERS
from agent.config import AgentConfig

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")
logger = logging.getLogger("agent")


async def handle_task(envelope: MessageEnvelope) -> ReplyEnvelope:
    capability = envelope.target.capability
    handler = HANDLERS.get(capability)
    if handler is None:
        return ReplyEnvelope.failure(
            envelope.correlation_id,
            source=os.environ.get("AGENT_NAME", "unknown"),
            error=f"Unknown capability: {capability}",
        )
    try:
        result = await handler(envelope.payload)
        return ReplyEnvelope.success(
            envelope.correlation_id,
            source=os.environ.get("AGENT_NAME", "unknown"),
            payload=result,
        )
    except Exception as exc:
        logger.exception("Handler failed for capability %s", capability)
        return ReplyEnvelope.failure(
            envelope.correlation_id,
            source=os.environ.get("AGENT_NAME", "unknown"),
            error=str(exc),
        )


async def main() -> None:
    config = AgentConfig.from_env()
    topic = task_topic(config.agent_name, config.capability)
    group_id = os.environ.get("CONSUMER_GROUP", f"agentos.{config.agent_name}.default")

    fabric = KafkaFabric(bootstrap_servers=config.kafka_bootstrap)
    await fabric.start_producer()

    logger.info("Agent %s listening on %s (group=%s)", config.agent_name, topic, group_id)

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(fabric.stop_producer()))

    await fabric.consume_tasks(topic, group_id, handle_task)


if __name__ == "__main__":
    asyncio.run(main())
