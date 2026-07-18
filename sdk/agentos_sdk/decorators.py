"""SDK decorators for registering orchestrators, services, tools, and capabilities."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

ServiceKind = str  # orchestrator | service | tool


class CapabilityMeta:
    def __init__(self, name: str, fn: Callable) -> None:
        self.name = name
        self.fn = fn


class ServiceMeta:
    def __init__(self, name: str, kind: ServiceKind) -> None:
        self.name = name
        self.kind = kind
        self.capabilities: dict[str, CapabilityMeta] = {}


def _service_decorator(kind: ServiceKind, name: str) -> Callable:
    def decorator(cls: type) -> type:
        meta = ServiceMeta(name=name, kind=kind)
        for attr_name in dir(cls):
            if attr_name.startswith("_"):
                continue
            attr = getattr(cls, attr_name)
            cap_name = getattr(attr, "_agentos_capability", None)
            if cap_name:
                meta.capabilities[cap_name] = CapabilityMeta(cap_name, attr)
        cls._agentos_service = meta  # type: ignore[attr-defined]
        return cls

    return decorator


def orchestrator(name: str) -> Callable:
    return _service_decorator("orchestrator", name)


def service(name: str) -> Callable:
    return _service_decorator("service", name)


def tool(name: str) -> Callable:
    return _service_decorator("tool", name)


def capability(name: str) -> Callable:
    def decorator(fn: Callable) -> Callable:
        fn._agentos_capability = name  # type: ignore[attr-defined]
        return fn

    return decorator


def get_service_meta(obj: Any) -> ServiceMeta | None:
    return getattr(obj, "_agentos_service", None) or getattr(type(obj), "_agentos_service", None)
