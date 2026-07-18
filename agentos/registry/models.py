"""Agent registry data models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class AgentCapability(BaseModel):
    name: str
    description: str = ""
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)


class ResourceRequirements(BaseModel):
    cpu: str = "0.5"
    memory: str = "256Mi"


class HealthCheckConfig(BaseModel):
    interval_seconds: int = 10
    timeout_seconds: int = 5


class AgentMetadata(BaseModel):
    name: str
    version: str
    description: str = ""


class AgentSpec(BaseModel):
    capabilities: list[AgentCapability]
    resources: ResourceRequirements = Field(default_factory=ResourceRequirements)
    secrets: list[str] = Field(default_factory=list)
    image: str
    healthcheck: HealthCheckConfig = Field(default_factory=HealthCheckConfig)


class AgentManifest(BaseModel):
    """Full agent manifest (agentos/v1)."""

    api_version: str = Field(alias="apiVersion", default="agentos/v1")
    kind: str = "Agent"
    metadata: AgentMetadata
    spec: AgentSpec

    model_config = {"populate_by_name": True}

    @property
    def full_name(self) -> str:
        return f"{self.metadata.name}:{self.metadata.version}"


class AgentRecord(BaseModel):
    """Registered agent stored in the registry."""

    manifest: AgentManifest
    registered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def name(self) -> str:
        return self.manifest.metadata.name

    @property
    def version(self) -> str:
        return self.manifest.metadata.version

    @property
    def capabilities(self) -> list[str]:
        return [c.name for c in self.manifest.spec.capabilities]
