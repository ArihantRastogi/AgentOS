"""Manifest validation."""

from __future__ import annotations

import re

from agentos.registry.models import AgentManifest

_NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")


class ManifestValidationError(ValueError):
    pass


def validate_manifest(manifest: AgentManifest) -> None:
    """Validate an agent manifest. Raises ManifestValidationError on failure."""
    if manifest.api_version != "agentos/v1":
        raise ManifestValidationError(
            f"Unsupported apiVersion: {manifest.api_version!r} (expected 'agentos/v1')"
        )
    if manifest.kind != "Agent":
        raise ManifestValidationError(f"Unsupported kind: {manifest.kind!r} (expected 'Agent')")

    name = manifest.metadata.name
    if not _NAME_RE.match(name):
        raise ManifestValidationError(
            f"Invalid agent name {name!r}: must match ^[a-z][a-z0-9-]{{0,62}}$"
        )

    version = manifest.metadata.version
    if not _VERSION_RE.match(version):
        raise ManifestValidationError(
            f"Invalid version {version!r}: must be semver (e.g. 1.0.0)"
        )

    if not manifest.spec.capabilities:
        raise ManifestValidationError("Agent must declare at least one capability")

    cap_names = [c.name for c in manifest.spec.capabilities]
    if len(cap_names) != len(set(cap_names)):
        raise ManifestValidationError("Duplicate capability names in manifest")

    for cap in manifest.spec.capabilities:
        if not _NAME_RE.match(cap.name):
            raise ManifestValidationError(
                f"Invalid capability name {cap.name!r}: must match ^[a-z][a-z0-9-]{{0,62}}$"
            )

    if not manifest.spec.image:
        raise ManifestValidationError("Agent spec.image is required")

    _validate_resources(manifest)


def _validate_resources(manifest: AgentManifest) -> None:
    cpu = manifest.spec.resources.cpu
    try:
        cpu_val = float(cpu)
        if cpu_val <= 0:
            raise ValueError
    except ValueError as exc:
        raise ManifestValidationError(f"Invalid CPU request {cpu!r}") from exc

    memory = manifest.spec.resources.memory
    if not memory.endswith("Mi") and not memory.endswith("Gi"):
        raise ManifestValidationError(
            f"Invalid memory request {memory!r}: must end with Mi or Gi"
        )
