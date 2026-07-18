"""Load handler modules and build a registry of callables."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

from agentos_sdk.decorators import ServiceMeta, get_service_meta


HandlerEntry = tuple[str, str, str, Any]  # kind, service, capability, callable


def load_handlers_from_dir(app_root: Path) -> dict[tuple[str, str], Any]:
    """Load all handler modules; return {(service_name, capability): async fn}."""
    handlers: dict[tuple[str, str], Any] = {}
    instances: dict[str, Any] = {}

    for py_file in sorted(app_root.rglob("handlers.py")):
        module_name = _module_name_for(app_root, py_file)
        mod = _load_module(module_name, py_file)
        for attr_name in dir(mod):
            if attr_name.startswith("_"):
                continue
            cls = getattr(mod, attr_name)
            if not isinstance(cls, type):
                continue
            meta: ServiceMeta | None = get_service_meta(cls)
            if meta is None:
                continue
            inst = cls()
            instances[meta.name] = inst
            for cap_name, cap_meta in meta.capabilities.items():
                bound = cap_meta.fn.__get__(inst, cls)
                handlers[(meta.name, cap_name)] = bound

    return handlers


def _module_name_for(app_root: Path, py_file: Path) -> str:
    rel = py_file.relative_to(app_root).with_suffix("")
    parts = list(rel.parts)
    root_id = abs(hash(str(app_root.resolve()))) % 10**8
    return f"_agentos_app_{root_id}." + ".".join(parts)


def _load_module(module_name: str, path: Path):
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod
