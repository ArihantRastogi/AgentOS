"""Unit tests for agent registry."""

import pytest

from agentos.registry.models import AgentCapability, AgentManifest, AgentMetadata, AgentSpec
from agentos.registry.store import AgentNotFoundError, AgentRegistry, DuplicateAgentError


def test_register_and_get(sample_manifest):
    reg = AgentRegistry()
    record = reg.register(sample_manifest)
    assert record.name == "echo"
    assert reg.get("echo", "1.0.0").name == "echo"


def test_duplicate_registration(sample_manifest):
    reg = AgentRegistry()
    reg.register(sample_manifest)
    with pytest.raises(DuplicateAgentError):
        reg.register(sample_manifest)


def test_not_found():
    reg = AgentRegistry()
    with pytest.raises(AgentNotFoundError):
        reg.get("missing", "1.0.0")


def test_list_by_capability(sample_manifest):
    reg = AgentRegistry()
    reg.register(sample_manifest)
    other = AgentManifest(
        metadata=AgentMetadata(name="upper", version="1.0.0"),
        spec=AgentSpec(
            capabilities=[AgentCapability(name="uppercase")],
            image="upper:1.0.0",
        ),
    )
    reg.register(other)
    assert len(reg.list_agents(capability="echo")) == 1
    assert len(reg.list_agents()) == 2


def test_delete(sample_manifest):
    reg = AgentRegistry()
    reg.register(sample_manifest)
    reg.delete("echo", "1.0.0")
    assert len(reg) == 0
