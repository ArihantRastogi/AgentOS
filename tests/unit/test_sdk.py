"""Tests for agentos-sdk decorators and runtime loading."""

from __future__ import annotations

from pathlib import Path

import pytest

from agentos_sdk import ServiceContext, capability, orchestrator, service, tool
from agentos_sdk.runtime import load_handlers_from_dir


@orchestrator("test-orch")
class TestOrch:
    @capability("go")
    async def go(self, payload: dict, ctx: ServiceContext) -> dict:
        return {"ok": True}


@service("test-svc")
class TestSvc:
    @capability("work")
    async def work(self, payload: dict, ctx: ServiceContext) -> dict:
        return payload


@tool("test-tool")
class TestTool:
    @capability("run")
    async def run(self, payload: dict, ctx: ServiceContext) -> dict:
        return {"tool": payload.get("x", 0) * 2}


def test_decorators_register_meta():
    assert TestOrch._agentos_service.name == "test-orch"
    assert "go" in TestOrch._agentos_service.capabilities


def test_load_handlers_from_text_pipeline(text_pipeline_dir: Path):
    handlers = load_handlers_from_dir(text_pipeline_dir)
    assert ("main", "process") in handlers
    assert ("uppercase", "apply") in handlers
    assert ("reverse", "apply") in handlers
    assert ("transformer", "transform") in handlers
    assert ("aggregator", "combine") in handlers


@pytest.mark.asyncio
async def test_load_handlers_from_data_workbench(data_workbench_dir: Path):
    handlers = load_handlers_from_dir(data_workbench_dir)
    assert ("coordinator", "run") in handlers
    assert ("parse_json", "parse") in handlers
    assert ("format_csv", "to_csv") in handlers
