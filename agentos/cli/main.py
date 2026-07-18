"""AgentOS CLI."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import click
import httpx
from rich.console import Console

from agentos.apps.parser import parse_app_file
from agentos.apps.validator import validate_app

console = Console()
DEFAULT_URL = "http://localhost:8090"


@click.group()
@click.option("--url", default=DEFAULT_URL, envvar="AGENTOS_URL", help="Control plane URL")
@click.pass_context
def cli(ctx, url: str):
    """AgentOS — agent app deployment platform."""
    ctx.ensure_object(dict)
    ctx.obj["url"] = url


@cli.command()
@click.pass_context
def health(ctx):
    """Check control plane health."""
    url = ctx.obj["url"]
    try:
        resp = httpx.get(f"{url}/health", timeout=5.0)
        resp.raise_for_status()
        data = resp.json()
        console.print(
            f"[green]✓ Control plane healthy[/green] at {url} "
            f"(apps={data.get('apps', 0)}, instances={data.get('instances', 0)})"
        )
    except Exception as exc:
        console.print(f"[red]✗ Cannot reach control plane at {url}: {exc}[/red]")
        sys.exit(1)


@cli.command()
@click.argument("app_yaml", type=click.Path(exists=True, dir_okay=False))
def validate(app_yaml: str):
    """Validate an app.yaml locally (no server needed)."""
    app = parse_app_file(Path(app_yaml))
    validate_app(app)
    console.print(f"[green]✓ Valid app[/green] {app.metadata.name}:{app.metadata.version}")


@cli.group()
def app():
    """Manage AgentOS apps."""


@app.command("load")
@click.argument("app_dir", type=click.Path(exists=True, file_okay=False))
@click.pass_context
def app_load(ctx, app_dir: str):
    """Register an app from a directory."""
    url = ctx.obj["url"]
    resp = httpx.post(f"{url}/apps/load", params={"path": app_dir}, timeout=30.0)
    if resp.status_code >= 400:
        console.print(f"[red]Load failed:[/red] {resp.text}")
        sys.exit(1)
    result = resp.json()
    console.print(f"[green]✓ Loaded[/green] {result['name']}:{result['version']}")


@app.command("list")
@click.pass_context
def app_list(ctx):
    """List registered apps."""
    url = ctx.obj["url"]
    resp = httpx.get(f"{url}/apps", timeout=10.0)
    resp.raise_for_status()
    for a in resp.json():
        console.print(f"  {a['name']}:{a['version']}  units={a['units']}")


@cli.group()
def instance():
    """Manage app instances."""


@instance.command("spawn")
@click.argument("name")
@click.argument("version")
@click.option("--label", required=True, help="Instance label (e.g. prod)")
@click.pass_context
def instance_spawn(ctx, name: str, version: str, label: str):
    """Spawn a new app instance."""
    url = ctx.obj["url"]
    resp = httpx.post(
        f"{url}/apps/{name}/{version}/instances",
        json={"label": label},
        timeout=60.0,
    )
    if resp.status_code >= 400:
        console.print(f"[red]Spawn failed:[/red] {resp.text}")
        sys.exit(1)
    result = resp.json()
    console.print(f"[green]✓ Instance[/green] {result['instance_id']} ({result['status']})")
    for route in result.get("routes", []):
        console.print(f"  API: POST {url}{route}")


@instance.command("list")
@click.pass_context
def instance_list(ctx):
    """List running app instances."""
    url = ctx.obj["url"]
    resp = httpx.get(f"{url}/instances", timeout=10.0)
    resp.raise_for_status()
    for i in resp.json():
        console.print(f"  {i['id']}  {i['app']}  {i['status']}")


@instance.command("stop")
@click.argument("instance_id")
@click.pass_context
def instance_stop(ctx, instance_id: str):
    """Stop and remove an app instance."""
    url = ctx.obj["url"]
    resp = httpx.delete(f"{url}/instances/{instance_id}", timeout=30.0)
    if resp.status_code >= 400:
        console.print(f"[red]Stop failed:[/red] {resp.text}")
        sys.exit(1)
    console.print(f"[green]✓ Stopped[/green] {instance_id}")
