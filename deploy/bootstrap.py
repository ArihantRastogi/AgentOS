#!/usr/bin/env python3
"""Bootstrap the platform: register sample apps."""

from __future__ import annotations

import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
CONTROL_PLANE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8090"

APPS = [
    ROOT / "templates/examples/text-pipeline",
    ROOT / "templates/examples/data-workbench",
]


def main() -> None:
    for path in APPS:
        name = path.name
        resp = httpx.post(
            f"{CONTROL_PLANE}/apps/load",
            params={"path": str(path)},
            timeout=30.0,
        )
        if resp.status_code == 409:
            print(f"  skip {name} (already registered)")
        elif resp.status_code >= 400:
            print(f"  FAIL {name}: {resp.text}")
            sys.exit(1)
        else:
            data = resp.json()
            print(f"  loaded {data['name']}:{data['version']}")
    print("Bootstrap complete.")


if __name__ == "__main__":
    main()
