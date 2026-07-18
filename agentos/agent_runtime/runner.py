"""Shared agent runtime — Kafka consumer loop wired to handler modules."""

from __future__ import annotations

import asyncio
import importlib
import logging
import os
import signal
import sys

from agentos.messaging.envelope import MessageEnvelope, ReplyEnvelope
from agentos.messaging.kafka_fabric import KafkaFabric
from agentos.messaging.topics import task_topic

logger = logging.getLogger(__name__)


def load_handlers(module_path: str) -> dict:
    mod = importlib.import_module(module_path)
    handlers = getattr(mod, "HANDLERS", None)
    if not handlers:
        raise RuntimeError(f"Module {module_path} has no HANDLERS dict")
    return handlers


async def run_agent(
    agent_name: str,
    capability: str,
    handlers_module: str,
    kafka_bootstrap: str | None = None,
    consumer_group: str | None = None,
) -> None:
    bootstrap = kafka_bootstrap or os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")
    group = consumer_group or os.environ.get("CONSUMER_GROUP", f"agentos.{agent_name}.default")
    handlers = load_handlers(handlers_module)
    topic = task_topic(agent_name, capability)

    fabric = KafkaFabric(bootstrap_servers=bootstrap)
    await fabric.start_producer()

    async def handle(envelope: MessageEnvelope) -> ReplyEnvelope:
        handler = handlers.get(capability)
        if handler is None:
            return ReplyEnvelope.failure(
                envelope.correlation_id,
                source=agent_name,
                error=f"Unknown capability: {capability}",
            )
        try:
            result = await handler(envelope.payload)
            return ReplyEnvelope.success(envelope.correlation_id, source=agent_name, payload=result)
        except Exception as exc:
            logger.exception("Handler failed")
            return ReplyEnvelope.failure(envelope.correlation_id, source=agent_name, error=str(exc))

    logger.info("Agent %s:%s listening on %s", agent_name, capability, topic)

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(fabric.stop_producer()))

    await fabric.consume_tasks(topic, group, handle)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")
    agent_name = os.environ["AGENT_NAME"]
    capability = os.environ.get("AGENT_CAPABILITY", "echo")
    handlers_module = os.environ.get("HANDLERS_MODULE", "handlers")
    asyncio.run(run_agent(agent_name, capability, handlers_module))


if __name__ == "__main__":
    main()
