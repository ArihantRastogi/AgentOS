"""In-memory agent registry."""

from __future__ import annotations

from agentos.registry.models import AgentManifest, AgentRecord
from agentos.registry.validator import ManifestValidationError, validate_manifest


class DuplicateAgentError(ValueError):
    pass


class AgentNotFoundError(KeyError):
    pass


class AgentRegistry:
    """Central store of registered agent definitions."""

    def __init__(self) -> None:
        self._agents: dict[str, AgentRecord] = {}

    def _key(self, name: str, version: str) -> str:
        return f"{name}:{version}"

    def register(self, manifest: AgentManifest) -> AgentRecord:
        validate_manifest(manifest)
        key = self._key(manifest.metadata.name, manifest.metadata.version)
        if key in self._agents:
            raise DuplicateAgentError(f"Agent {key} is already registered")
        record = AgentRecord(manifest=manifest)
        self._agents[key] = record
        return record

    def get(self, name: str, version: str) -> AgentRecord:
        key = self._key(name, version)
        if key not in self._agents:
            raise AgentNotFoundError(f"Agent {key} not found")
        return self._agents[key]

    def list_agents(
        self,
        name: str | None = None,
        capability: str | None = None,
    ) -> list[AgentRecord]:
        records = list(self._agents.values())
        if name is not None:
            records = [r for r in records if r.name == name]
        if capability is not None:
            records = [r for r in records if capability in r.capabilities]
        return sorted(records, key=lambda r: (r.name, r.version))

    def delete(self, name: str, version: str) -> None:
        key = self._key(name, version)
        if key not in self._agents:
            raise AgentNotFoundError(f"Agent {key} not found")
        del self._agents[key]

    def __len__(self) -> int:
        return len(self._agents)
