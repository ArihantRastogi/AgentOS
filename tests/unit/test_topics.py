"""Unit tests for Kafka topic helpers."""

from agentos.messaging.topics import (
    DLQ_TOPIC,
    REPLIES_TOPIC,
    consumer_group,
    task_topic,
)


def test_task_topic():
    assert task_topic("echo", "echo") == "agentos.tasks.echo.echo"


def test_consumer_group():
    assert consumer_group("echo", "dep_abc") == "agentos.echo.dep_abc"


def test_constants():
    assert REPLIES_TOPIC == "agentos.replies"
    assert DLQ_TOPIC == "agentos.dlq"
