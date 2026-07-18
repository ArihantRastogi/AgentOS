"""Unit tests for message envelope serialization."""

from agentos.messaging.envelope import MessageEnvelope, MessageStatus, MessageTarget, ReplyEnvelope


def test_message_envelope_roundtrip():
    env = MessageEnvelope(
        source="orchestrator",
        target=MessageTarget(agent="echo", capability="echo"),
        payload={"message": "hello"},
    )
    restored = MessageEnvelope.from_kafka_value(env.to_kafka_value())
    assert restored.source == "orchestrator"
    assert restored.target.agent == "echo"
    assert restored.payload == {"message": "hello"}
    assert restored.correlation_id == env.correlation_id


def test_task_topic():
    env = MessageEnvelope(
        source="test",
        target=MessageTarget(agent="summarizer", capability="summarize"),
    )
    assert env.task_topic() == "agentos.tasks.summarizer.summarize"


def test_reply_success():
    reply = ReplyEnvelope.success("corr_abc", "echo", {"message": "hello"})
    assert reply.status == MessageStatus.COMPLETED
    assert reply.correlation_id == "corr_abc"
    assert reply.error is None


def test_reply_failure():
    reply = ReplyEnvelope.failure("corr_abc", "echo", "something broke")
    assert reply.status == MessageStatus.FAILED
    assert reply.error == "something broke"


def test_reply_roundtrip():
    reply = ReplyEnvelope.success("corr_xyz", "echo", {"ok": True})
    restored = ReplyEnvelope.from_kafka_value(reply.to_kafka_value())
    assert restored.status == MessageStatus.COMPLETED
    assert restored.payload == {"ok": True}
