"""UI zip upload integration test."""

import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from agentos.api.main import app

client = TestClient(app)
EXAMPLES = Path(__file__).resolve().parent.parent.parent / "templates" / "examples"


def _zip_dir(src: Path) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for f in src.rglob("*"):
            if f.is_file():
                zf.write(f, f.relative_to(src))
    return buf.getvalue()


def test_upload_app_zip_via_api():
    data = _zip_dir(EXAMPLES / "text-pipeline")
    resp = client.post(
        "/apps/upload",
        files={"file": ("text-pipeline.zip", data, "application/zip")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "text-pipeline"
    assert "main" in body["services"]
