"""Integration tests for control plane REST API."""

from pathlib import Path

TEXT_PIPELINE = Path(__file__).resolve().parents[2] / "templates/examples/text-pipeline"


def test_health(api_client):
    resp = api_client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "apps" in data


def test_load_app_and_spawn(api_client):
    resp = api_client.post("/apps/load", params={"path": str(TEXT_PIPELINE)})
    assert resp.status_code == 200
    assert resp.json()["name"] == "text-pipeline"

    resp = api_client.post("/apps/text-pipeline/1.0.0/instances", json={"label": "test-api"})
    assert resp.status_code == 200
    assert resp.json()["instance_id"] == "test-api"

    resp = api_client.post("/instances/test-api/v1/process", json={"text": "hi"})
    assert resp.status_code == 200
    assert "result" in resp.json()

    resp = api_client.delete("/instances/test-api")
    assert resp.status_code == 200
