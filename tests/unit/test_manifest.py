"""Unit tests for manifest validation."""

import pytest

from agentos.registry.models import AgentCapability, AgentManifest, AgentMetadata, AgentSpec
from agentos.registry.validator import ManifestValidationError, validate_manifest


def test_valid_manifest(sample_manifest):
    validate_manifest(sample_manifest)


def test_invalid_api_version():
    m = AgentManifest(
        apiVersion="agentos/v2",
        metadata=AgentMetadata(name="echo", version="1.0.0"),
        spec=AgentSpec(
            capabilities=[AgentCapability(name="echo")],
            image="echo:1.0.0",
        ),
    )
    with pytest.raises(ManifestValidationError, match="apiVersion"):
        validate_manifest(m)


def test_invalid_name():
    m = AgentManifest(
        metadata=AgentMetadata(name="Echo-Agent", version="1.0.0"),
        spec=AgentSpec(
            capabilities=[AgentCapability(name="echo")],
            image="echo:1.0.0",
        ),
    )
    with pytest.raises(ManifestValidationError, match="name"):
        validate_manifest(m)


def test_invalid_version():
    m = AgentManifest(
        metadata=AgentMetadata(name="echo", version="latest"),
        spec=AgentSpec(
            capabilities=[AgentCapability(name="echo")],
            image="echo:1.0.0",
        ),
    )
    with pytest.raises(ManifestValidationError, match="version"):
        validate_manifest(m)


def test_no_capabilities():
    m = AgentManifest(
        metadata=AgentMetadata(name="echo", version="1.0.0"),
        spec=AgentSpec(capabilities=[], image="echo:1.0.0"),
    )
    with pytest.raises(ManifestValidationError, match="capability"):
        validate_manifest(m)


def test_duplicate_capabilities():
    m = AgentManifest(
        metadata=AgentMetadata(name="echo", version="1.0.0"),
        spec=AgentSpec(
            capabilities=[
                AgentCapability(name="echo"),
                AgentCapability(name="echo"),
            ],
            image="echo:1.0.0",
        ),
    )
    with pytest.raises(ManifestValidationError, match="Duplicate"):
        validate_manifest(m)


def test_missing_image():
    m = AgentManifest(
        metadata=AgentMetadata(name="echo", version="1.0.0"),
        spec=AgentSpec(
            capabilities=[AgentCapability(name="echo")],
            image="",
        ),
    )
    with pytest.raises(ManifestValidationError, match="image"):
        validate_manifest(m)
