"""Uppercase agent example."""

from __future__ import annotations

from typing import Any, Awaitable, Callable

Handler = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]

HANDLERS: dict[str, Handler] = {}


async def uppercase(payload: dict) -> dict:
    text = payload.get("text", "")
    return {"text": text.upper()}


HANDLERS["uppercase"] = uppercase
