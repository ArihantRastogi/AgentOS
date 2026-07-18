"""Shared test fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from agentos.apps.models import AppDefinition, AppMetadata, AppSpec, CapabilitySpec, GatewayRouteSpec, ScalingSpec, ServiceUnitSpec
from agentos.platform.bootstrap import Platform
from agentos.registry.models import (
    AgentCapability,
    AgentManifest,
    AgentMetadata,
    AgentSpec,
)
from agentos.registry.store import AgentRegistry
from agentos.scheduler.models import Node, ResourceCapacity
from agentos.scheduler.placement import Scheduler

EXAMPLES = Path(__file__).resolve().parent.parent / "templates" / "examples"


@pytest.fixture
def sample_manifest() -> AgentManifest:
    return AgentManifest(
        metadata=AgentMetadata(name="echo", version="1.0.0", description="test"),
        spec=AgentSpec(
            capabilities=[AgentCapability(name="echo", description="echo back")],
            image="echo:1.0.0",
        ),
    )


@pytest.fixture
def registry(sample_manifest: AgentManifest) -> AgentRegistry:
    reg = AgentRegistry()
    reg.register(sample_manifest)
    return reg


@pytest.fixture
def scheduler() -> Scheduler:
    s = Scheduler()
    s.add_node(Node(id="node-1", capacity=ResourceCapacity(cpu=4.0, memory_mib=8192)))
    s.add_node(Node(id="node-2", capacity=ResourceCapacity(cpu=4.0, memory_mib=8192)))
    return s


@pytest.fixture
def minimal_app() -> AppDefinition:
    return AppDefinition(
        metadata=AppMetadata(name="test-app", version="1.0.0"),
        spec=AppSpec(
            orchestrators=[
                ServiceUnitSpec(
                    name="main",
                    invokes=["helper"],
                    capabilities=[CapabilitySpec(name="ping")],
                ),
            ],
            services=[
                ServiceUnitSpec(
                    name="helper",
                    capabilities=[CapabilitySpec(name="echo")],
                ),
            ],
            gateway={"routes": [{"path": "/v1/ping", "method": "POST", "orchestrator": "main", "capability": "ping"}]},
        ),
    )


@pytest.fixture
async def platform(tmp_path) -> Platform:
    p = Platform(storage_root=tmp_path / "apps")
    await p.ensure_local_node()
    return p


@pytest.fixture
def api_client(tmp_path):
    """Fresh platform + TestClient with startup (local node registered)."""
    import asyncio

    from fastapi.testclient import TestClient

    from agentos.api import main as api_main

    api_main.platform = Platform(storage_root=tmp_path / "apps")
    asyncio.run(api_main.platform.ensure_local_node())
    with TestClient(api_main.app) as client:
        yield client


@pytest.fixture
def text_pipeline_dir() -> Path:
    return EXAMPLES / "text-pipeline"


@pytest.fixture
def data_workbench_dir() -> Path:
    return EXAMPLES / "data-workbench"
