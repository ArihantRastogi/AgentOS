"""API error handling tests."""


def test_spawn_unknown_app(api_client):
    resp = api_client.post("/apps/unknown/1.0.0/instances", json={"label": "x"})
    assert resp.status_code == 404


def test_stop_unknown_instance(api_client):
    resp = api_client.delete("/instances/nonexistent")
    assert resp.status_code == 404


def test_gateway_unknown_instance(api_client):
    resp = api_client.post("/instances/nope/v1/x", json={})
    assert resp.status_code >= 400


def test_validate_invalid_app_yaml(api_client):
    resp = api_client.post("/apps/validate", json={"yaml": "kind: App\nmetadata: {}"})
    assert resp.status_code == 400
