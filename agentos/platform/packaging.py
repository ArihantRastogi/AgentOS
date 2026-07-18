"""Zip upload, extract, validate, and register AppDefinition."""

from __future__ import annotations

import shutil
import tempfile
import zipfile
from pathlib import Path

from agentos.apps.models import AppDefinition
from agentos.apps.parser import parse_app_file
from agentos.apps.validator import validate_app
from agentos.registry.resource_registry import AppDefinitionRecord, DuplicateAppError, ResourceRegistry


class PackagingError(ValueError):
    pass


def find_app_root(extracted: Path) -> Path:
    """Locate app.yaml — accepts root or single nested folder (common zip layout)."""
    direct = extracted / "app.yaml"
    if direct.is_file():
        return extracted

    candidates: list[Path] = []
    for child in sorted(extracted.iterdir()):
        if not child.is_dir():
            continue
        name = child.name
        if name.startswith("__") or name.startswith("."):
            continue
        if (child / "app.yaml").is_file():
            candidates.append(child)

    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        names = ", ".join(c.name for c in candidates)
        raise PackagingError(
            f"Zip contains multiple app folders ({names}); use one app per zip"
        )
    raise PackagingError(
        "Zip must contain app.yaml at root or inside a single top-level folder "
        "(e.g. zip the folder contents, or zip text-pipeline/ so it includes app.yaml)"
    )


class PackagingService:
    def __init__(self, registry: ResourceRegistry, storage_root: Path | None = None) -> None:
        self.registry = registry
        self.storage_root = storage_root or Path(tempfile.gettempdir()) / "agentos-apps"
        self.storage_root.mkdir(parents=True, exist_ok=True)

    def upload_zip(self, zip_path: Path) -> AppDefinitionRecord:
        if not zip_path.exists():
            raise PackagingError(f"Zip not found: {zip_path}")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with zipfile.ZipFile(zip_path) as zf:
                zf.extractall(tmp_path)
            app_root = find_app_root(tmp_path)
            app = parse_app_file(app_root / "app.yaml")
            validate_app(app)
            dest = self.storage_root / app.metadata.name / app.metadata.version
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(app_root, dest)
            return self.registry.register_app(app, str(dest))

    def upload_bytes(self, data: bytes, filename: str = "app.zip") -> AppDefinitionRecord:
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = Path(tmp) / filename
            zip_path.write_bytes(data)
            return self.upload_zip(zip_path)

    def load_from_dir(self, app_dir: Path) -> AppDefinitionRecord:
        app_yaml = app_dir / "app.yaml"
        if not app_yaml.exists():
            raise PackagingError(f"No app.yaml in {app_dir}")
        app = parse_app_file(app_yaml)
        validate_app(app)
        dest = self.storage_root / app.metadata.name / app.metadata.version
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(app_dir, dest)
        return self.registry.register_app(app, str(dest))
