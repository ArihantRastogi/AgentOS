"""End-to-end validation against a running stack."""

from __future__ import annotations

import socket
from pathlib import Path

import httpx
import pytest

CONTROL_PLANE = "http://localhost:8090"
ROOT = Path(__file__).resolve().parents[2]


def _service_up(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


pytestmark = pytest.mark.e2e


@pytest.mark.skipif(not _service_up("localhost", 8090), reason="Control plane not running")
def test_control_plane_health():
    resp = httpx.get(f"{CONTROL_PLANE}/health", timeout=5.0)
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.skipif(not _service_up("localhost", 8090), reason="Control plane not running")
def test_app_load_spawn_gateway():
    app_dir = ROOT / "templates/examples/text-pipeline"
    resp = httpx.post(f"{CONTROL_PLANE}/apps/load", params={"path": str(app_dir)}, timeout=30.0)
    assert resp.status_code in (200, 409)

    resp = httpx.post(
        f"{CONTROL_PLANE}/apps/text-pipeline/1.0.0/instances",
        json={"label": "e2e-demo"},
        timeout=30.0,
    )
    if resp.status_code == 400 and "already exists" in resp.text:
        httpx.delete(f"{CONTROL_PLANE}/instances/e2e-demo", timeout=10.0)
        resp = httpx.post(
            f"{CONTROL_PLANE}/apps/text-pipeline/1.0.0/instances",
            json={"label": "e2e-demo"},
            timeout=30.0,
        )
    assert resp.status_code == 200, resp.text

    resp = httpx.post(
        f"{CONTROL_PLANE}/instances/e2e-demo/v1/process",
        json={"text": "hello"},
        timeout=30.0,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body.get("pipeline") == "text-pipeline"
    assert "HELLO" in body.get("result", "")
