"""In-process task dispatch for app instances."""

from __future__ import annotations

import inspect
from typing import Any, Callable, Awaitable

from agentos_sdk.context import ServiceContext


class DispatchError(RuntimeError):
    pass


class LocalDispatcher:
    """Routes ctx.call() and gateway requests to loaded handler functions."""

    def __init__(self) -> None:
        self._handlers: dict[str, dict[tuple[str, str], Callable]] = {}

    def register_instance(self, instance_id: str, handlers: dict[tuple[str, str], Callable]) -> None:
        self._handlers[instance_id] = handlers

    def unregister_instance(self, instance_id: str) -> None:
        self._handlers.pop(instance_id, None)

    async def call(
        self,
        instance_id: str,
        service: str,
        capability: str,
        payload: dict[str, Any],
        source: str = "gateway",
    ) -> dict[str, Any]:
        inst_handlers = self._handlers.get(instance_id)
        if inst_handlers is None:
            raise DispatchError(f"No handlers for instance {instance_id}")
        fn = inst_handlers.get((service, capability))
        if fn is None:
            raise DispatchError(f"Unknown {service}.{capability} in instance {instance_id}")

        async def dispatch(_iid: str, target: str, cap: str, pl: dict) -> dict:
            return await self.call(_iid, target, cap, pl, source=service)

        ctx = ServiceContext(instance_id, service, dispatch)
        result = fn(payload, ctx)
        if inspect.isawaitable(result):
            result = await result
        if not isinstance(result, dict):
            return {"result": result}
        return result
