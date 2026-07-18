"""Parse app.yaml from bytes or path."""

from __future__ import annotations

from pathlib import Path

import yaml

from agentos.apps.models import AppDefinition


def parse_app_yaml(text: str) -> AppDefinition:
    data = yaml.safe_load(text)
    return AppDefinition.model_validate(data)


def parse_app_file(path: Path | str) -> AppDefinition:
    return parse_app_yaml(Path(path).read_text())
