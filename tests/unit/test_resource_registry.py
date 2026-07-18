"""Tests for resource registry."""

from __future__ import annotations

import pytest

from agentos.apps.models import AppMetadata, AppDefinition, AppSpec
from agentos.registry.resource_registry import (
    AppNotFoundError,
    DuplicateAppError,
    ReplicaRecord,
    ResourceNodeRecord,
    ResourceRegistry,
)


def test_register_app(minimal_app):
    reg = ResourceRegistry()
    reg.register_app(minimal_app, "/tmp/bundle")
    assert len(reg.list_apps()) == 1


def test_duplicate_app(minimal_app):
    reg = ResourceRegistry()
    reg.register_app(minimal_app, "/tmp/bundle")
    with pytest.raises(DuplicateAppError):
        reg.register_app(minimal_app, "/tmp/bundle2")


def test_instance_lifecycle(minimal_app):
    reg = ResourceRegistry()
    reg.register_app(minimal_app, "/tmp/bundle")
    inst = reg.create_instance("test-app", "1.0.0", "prod")
    assert inst.id == "prod"
    reg.delete_instance("prod")
    with pytest.raises(Exception):
        reg.get_instance("prod")


def test_replicas_and_nodes(minimal_app):
    reg = ResourceRegistry()
    node = ResourceNodeRecord(id="n1", name="local", capacity_cpu=4, capacity_memory_mib=8192)
    reg.register_node(node)
    reg.add_replica(ReplicaRecord(id="r1", instance_id="prod", service_name="main", node_id="n1"))
    reps = reg.list_replicas("prod", "main")
    assert len(reps) == 1
    reg.record_dispatch("r1")
    assert reg.get_replica("r1").in_flight == 1
