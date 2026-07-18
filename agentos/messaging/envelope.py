"""Kafka message envelope schema — wire format for all inter-agent communication."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class MessageTarget(BaseModel):
    agent: str
    capability: str


class MessageHeaders(BaseModel):
    timeout_ms: int = 30_000
    retry_count: int = 0
    max_retries: int = 3


class MessageEnvelope(BaseModel):
    """Task request published to agentos.tasks.<agent>.<capability>."""

    envelope_version: str = "1.0"
    message_id: str = Field(default_factory=lambda: _new_id("msg"))
    correlation_id: str = Field(default_factory=lambda: _new_id("corr"))
    timestamp: datetime = Field(default_factory=_utcnow)
    source: str
    target: MessageTarget
    reply_to: str = "agentos.replies"
    payload: dict[str, Any] = Field(default_factory=dict)
    headers: MessageHeaders = Field(default_factory=MessageHeaders)

    def task_topic(self) -> str:
        return f"agentos.tasks.{self.target.agent}.{self.target.capability}"

    def to_kafka_value(self) -> bytes:
        return self.model_dump_json().encode()

    @classmethod
    def from_kafka_value(cls, data: bytes) -> MessageEnvelope:
        return cls.model_validate_json(data)


class MessageStatus(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


class ReplyEnvelope(BaseModel):
    """Task reply published to agentos.replies."""

    envelope_version: str = "1.0"
    message_id: str = Field(default_factory=lambda: _new_id("msg"))
    correlation_id: str
    timestamp: datetime = Field(default_factory=_utcnow)
    source: str
    status: MessageStatus
    payload: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None

    def to_kafka_value(self) -> bytes:
        return self.model_dump_json().encode()

    @classmethod
    def from_kafka_value(cls, data: bytes) -> ReplyEnvelope:
        return cls.model_validate_json(data)

    @classmethod
    def success(
        cls,
        correlation_id: str,
        source: str,
        payload: dict[str, Any],
    ) -> ReplyEnvelope:
        return cls(
            correlation_id=correlation_id,
            source=source,
            status=MessageStatus.COMPLETED,
            payload=payload,
        )

    @classmethod
    def failure(
        cls,
        correlation_id: str,
        source: str,
        error: str,
    ) -> ReplyEnvelope:
        return cls(
            correlation_id=correlation_id,
            source=source,
            status=MessageStatus.FAILED,
            error=error,
        )
