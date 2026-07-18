"""Capability handler functions — one async function per capability."""

from __future__ import annotations

from typing import Any, Callable, Awaitable

Handler = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]

HANDLERS: dict[str, Handler] = {}


def register(name: str):
    def decorator(fn: Handler) -> Handler:
        HANDLERS[name] = fn
        return fn
    return decorator


@register("echo")
async def echo(payload: dict) -> dict:
    return {"message": payload.get("message", "")}
