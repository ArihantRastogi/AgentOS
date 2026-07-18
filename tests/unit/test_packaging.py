"""Tests for zip packaging."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from agentos.platform.bootstrap import Platform
from agentos.platform.packaging import find_app_root


@pytest.mark.asyncio
async def test_upload_zip(tmp_path, text_pipeline_dir: Path):
    platform = Platform(storage_root=tmp_path / "apps")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for f in text_pipeline_dir.rglob("*"):
            if f.is_file():
                zf.write(f, f.relative_to(text_pipeline_dir))
    record = platform.packaging.upload_bytes(buf.getvalue())
    assert record.definition.metadata.name == "text-pipeline"


@pytest.mark.asyncio
async def test_upload_zip_nested_folder(tmp_path, text_pipeline_dir: Path):
    """Zip created as: zip -r app.zip text-pipeline/ (app.yaml one level deep)."""
    platform = Platform(storage_root=tmp_path / "apps")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for f in text_pipeline_dir.rglob("*"):
            if f.is_file():
                arc = Path("text-pipeline") / f.relative_to(text_pipeline_dir)
                zf.write(f, arc)
    record = platform.packaging.upload_bytes(buf.getvalue())
    assert record.definition.metadata.name == "text-pipeline"


def test_find_app_root_flat(tmp_path, text_pipeline_dir: Path):
    dest = tmp_path / "flat"
    dest.mkdir()
    (dest / "app.yaml").write_text((text_pipeline_dir / "app.yaml").read_text())
    assert find_app_root(dest) == dest


def test_find_app_root_nested(tmp_path, text_pipeline_dir: Path):
    import shutil
    nested = tmp_path / "nested" / "text-pipeline"
    shutil.copytree(text_pipeline_dir, nested)
    assert find_app_root(tmp_path / "nested") == nested


@pytest.mark.asyncio
async def test_allocator_reconcile(tmp_path, text_pipeline_dir: Path):
    platform = Platform(storage_root=tmp_path / "apps")
    await platform.ensure_local_node()
    platform.packaging.load_from_dir(text_pipeline_dir)
    await platform.instances.spawn("text-pipeline", "1.0.0", "prod")
    result = await platform.allocator.reconcile_instance("prod")
    assert "main" in result
    assert result["main"] >= 1
