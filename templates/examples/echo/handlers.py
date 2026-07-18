"""Complete echo agent example."""

from __future__ import annotations

from typing import Any, Awaitable, Callable

Handler = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]

HANDLERS: dict[str, Handler] = {}


async def echo(payload: dict) -> dict:
    msg = payload.get("message") or payload.get("text", "")
    return {"message": msg}


HANDLERS["echo"] = echo
