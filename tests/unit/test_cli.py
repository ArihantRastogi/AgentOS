"""Unit tests for CLI validate command."""

from click.testing import CliRunner

from agentos.cli.main import cli


def test_validate_app_yaml(tmp_path):
    app_yaml = tmp_path / "app.yaml"
    app_yaml.write_text("""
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
""")
    runner = CliRunner()
    result = runner.invoke(cli, ["validate", str(app_yaml)])
    assert result.exit_code == 0
    assert "Valid app" in result.output


def test_validate_invalid_app_yaml(tmp_path):
    app_yaml = tmp_path / "app.yaml"
    app_yaml.write_text("apiVersion: agentos/v1\nkind: App\nmetadata: {}\n")
    runner = CliRunner()
    result = runner.invoke(cli, ["validate", str(app_yaml)])
    assert result.exit_code != 0
