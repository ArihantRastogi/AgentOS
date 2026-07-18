"""Unit tests for example agent handlers."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load_handlers(rel_path: str):
    path = ROOT / rel_path
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.HANDLERS


@pytest.mark.asyncio
async def test_echo_handler():
    handlers = _load_handlers("templates/examples/echo/handlers.py")
    result = await handlers["echo"]({"message": "hello"})
    assert result == {"message": "hello"}


@pytest.mark.asyncio
async def test_echo_handler_accepts_text():
    handlers = _load_handlers("templates/examples/echo/handlers.py")
    result = await handlers["echo"]({"text": "hello"})
    assert result == {"message": "hello"}


@pytest.mark.asyncio
async def test_upper_handler():
    handlers = _load_handlers("templates/examples/upper/handlers.py")
    result = await handlers["uppercase"]({"text": "hello"})
    assert result == {"text": "HELLO"}
