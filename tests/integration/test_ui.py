"""Tests for manifest validate endpoint and UI route."""

VALID_APP = """
apiVersion: agentos/v1
kind: App
metadata:
  name: mini
  version: "1.0.0"
spec:
  orchestrators:
    - name: main
      invokes: [helper]
      capabilities:
        - name: ping
  services:
    - name: helper
      capabilities:
        - name: echo
  gateway:
    routes:
      - path: /v1/ping
        method: POST
        orchestrator: main
        capability: ping
"""


def test_ui_served(api_client):
    resp = api_client.get("/")
    assert resp.status_code == 200
    assert "AgentOS Dev Portal" in resp.text
    assert "Upload app zip" in resp.text


def test_validate_app_yaml(api_client):
    resp = api_client.post("/apps/validate", json={"yaml": VALID_APP})
    assert resp.status_code == 200
    assert resp.json()["valid"] is True


def test_validate_invalid_app_yaml(api_client):
    resp = api_client.post("/apps/validate", json={"yaml": "not: valid"})
    assert resp.status_code == 400
