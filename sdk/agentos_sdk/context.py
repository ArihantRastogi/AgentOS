"""ServiceContext — call other services within the same app instance."""

from __future__ import annotations

from typing import Any, Callable, Awaitable


class ServiceContext:
    """Platform-injected context for inter-service calls within an AppInstance."""

    def __init__(
        self,
        instance_id: str,
        service_name: str,
        dispatcher: Callable[[str, str, str, dict], Awaitable[dict]],
    ) -> None:
        self.instance_id = instance_id
        self.service_name = service_name
        self._dispatch = dispatcher

    async def call(self, target: str, capability: str, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._dispatch(self.instance_id, target, capability, payload)
