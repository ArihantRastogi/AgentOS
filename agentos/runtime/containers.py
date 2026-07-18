"""Container runtime detection — Docker or Podman."""

from __future__ import annotations

import os


def podman_socket() -> str | None:
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime_dir:
        return None
    sock = os.path.join(runtime_dir, "podman", "podman.sock")
    return f"unix://{sock}" if os.path.exists(sock) else None


def configure_container_env() -> str | None:
    """Configure DOCKER_HOST for Podman if needed. Returns runtime name."""
    import subprocess

    try:
        subprocess.run(["docker", "info"], capture_output=True, check=True, timeout=5)
        return "docker"
    except Exception:
        pass

    sock = podman_socket()
    if sock:
        os.environ["DOCKER_HOST"] = sock
        return "podman"

    try:
        subprocess.run(["podman", "info"], capture_output=True, check=True, timeout=5)
        return "podman"
    except Exception:
        return None
