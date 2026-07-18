"""End-to-end platform flow with sample apps."""

from __future__ import annotations

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from agentos.api.main import app as fastapi_app
from agentos.platform.bootstrap import Platform


@pytest.fixture
async def client(tmp_path):
    from agentos.api import main as api_main

    api_main.platform = Platform(storage_root=tmp_path / "apps")
    await api_main.platform.ensure_local_node()
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_text_pipeline_e2e(client: AsyncClient, text_pipeline_dir: Path):
    resp = await client.post("/apps/load", params={"path": str(text_pipeline_dir)})
    assert resp.status_code == 200
    assert resp.json()["name"] == "text-pipeline"

    resp = await client.post(
        "/apps/text-pipeline/1.0.0/instances",
        json={"label": "demo"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["instance_id"] == "demo"
    assert "/instances/demo/v1/process" in data["routes"][0]

    resp = await client.post("/instances/demo/v1/process", json={"text": "hello"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["pipeline"] == "text-pipeline"
    assert "HELLO" in body["result"]
    assert "olleh" in body["result"]


@pytest.mark.asyncio
async def test_data_workbench_e2e(client: AsyncClient, data_workbench_dir: Path):
    resp = await client.post("/apps/load", params={"path": str(data_workbench_dir)})
    assert resp.status_code == 200

    resp = await client.post(
        "/apps/data-workbench/1.0.0/instances",
        json={"label": "wb"},
    )
    assert resp.status_code == 200

    resp = await client.post(
        "/instances/wb/v1/run",
        json={"raw": '{"id": "42", "name": "alice"}'},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is True
    assert body["record_count"] == 1
    assert "alice" in body["csv"]


@pytest.mark.asyncio
async def test_multiple_instances_isolated(client: AsyncClient, text_pipeline_dir: Path):
    await client.post("/apps/load", params={"path": str(text_pipeline_dir)})
    await client.post("/apps/text-pipeline/1.0.0/instances", json={"label": "a"})
    await client.post("/apps/text-pipeline/1.0.0/instances", json={"label": "b"})

    r1 = await client.post("/instances/a/v1/process", json={"text": "x"})
    r2 = await client.post("/instances/b/v1/process", json={"text": "y"})
    assert r1.json()["result"] != r2.json()["result"]


@pytest.mark.asyncio
async def test_stop_instance(client: AsyncClient, text_pipeline_dir: Path):
    await client.post("/apps/load", params={"path": str(text_pipeline_dir)})
    await client.post("/apps/text-pipeline/1.0.0/instances", json={"label": "tmp"})
    resp = await client.delete("/instances/tmp")
    assert resp.status_code == 200
    resp = await client.post("/instances/tmp/v1/process", json={"text": "hi"})
    assert resp.status_code >= 400


@pytest.mark.asyncio
async def test_health_lists_platform(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "nodes" in data
