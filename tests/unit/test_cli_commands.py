"""CLI tests."""

from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from agentos.cli.main import cli


def test_app_load_command(text_pipeline_dir):
    runner = CliRunner()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"name": "text-pipeline", "version": "1.0.0"}

    with patch("agentos.cli.main.httpx.post", return_value=mock_resp):
        result = runner.invoke(
            cli, ["--url", "http://test", "app", "load", str(text_pipeline_dir)]
        )
    assert result.exit_code == 0
    assert "text-pipeline" in result.output


def test_instance_spawn_command():
    runner = CliRunner()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "instance_id": "demo",
        "status": "running",
        "routes": ["/instances/demo/v1/process"],
    }

    with patch("agentos.cli.main.httpx.post", return_value=mock_resp):
        result = runner.invoke(cli, [
            "--url", "http://test", "instance", "spawn",
            "text-pipeline", "1.0.0", "--label", "demo",
        ])
    assert result.exit_code == 0
    assert "demo" in result.output
