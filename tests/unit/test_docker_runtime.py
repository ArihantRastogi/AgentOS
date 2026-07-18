"""Unit tests for DockerRuntime with mocked docker SDK."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agentos.runtime.docker import DockerNotAvailableError, DockerRuntime


def test_start_and_stop_pod():
    runtime = DockerRuntime()
    mock_client = MagicMock()
    mock_container = MagicMock()
    mock_container.id = "container_abc"
    mock_client.containers.run.return_value = mock_container
    mock_client.ping.return_value = True
    runtime._client = mock_client

    cid = runtime.start_pod(
        pod_id="pod_1",
        image="agentos-echo:1.0.0",
        agent_name="echo",
        capability="echo",
        deployment_id="dep_1",
    )
    assert cid == "container_abc"
    runtime.stop_pod("pod_1")
    mock_client.containers.get.assert_called()


def test_is_healthy():
    runtime = DockerRuntime()
    mock_client = MagicMock()
    mock_container = MagicMock()
    mock_container.status = "running"
    mock_client.containers.get.return_value = mock_container
    runtime._client = mock_client
    runtime._containers["pod_1"] = "cid_1"

    assert runtime.is_healthy("pod_1") is True


def test_available_false_when_no_docker():
    runtime = DockerRuntime()
    runtime._client = None
    with patch("docker.from_env", side_effect=Exception("no docker")):
        assert runtime.available is False



def test_list_running():
    runtime = DockerRuntime()
    mock_client = MagicMock()
    mock_container = MagicMock()
    mock_container.status = "running"
    mock_client.containers.get.return_value = mock_container
    runtime._client = mock_client
    runtime._containers["pod_1"] = "cid_1"

    result = runtime.list_running()
    assert len(result) == 1
    assert result[0]["pod_id"] == "pod_1"
