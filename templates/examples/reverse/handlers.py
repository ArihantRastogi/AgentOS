"""Reverse agent — example custom agent."""

from __future__ import annotations

HANDLERS = {}


async def reverse(payload: dict) -> dict:
    text = payload.get("text", "")
    return {"text": text[::-1]}


HANDLERS["reverse"] = reverse
