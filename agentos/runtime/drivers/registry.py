"""Driver registry."""

from __future__ import annotations

from agentos.registry.resource_registry import AccessType
from agentos.runtime.drivers.base import RuntimeDriver
from agentos.runtime.drivers.local import LocalDriver


class DriverRegistry:
    def __init__(self) -> None:
        self._drivers: dict[AccessType, RuntimeDriver] = {
            AccessType.LOCAL: LocalDriver(),
        }

    def register(self, access_type: AccessType, driver: RuntimeDriver) -> None:
        self._drivers[access_type] = driver

    def get(self, access_type: AccessType) -> RuntimeDriver:
        if access_type not in self._drivers:
            raise KeyError(f"No driver for {access_type}")
        return self._drivers[access_type]
