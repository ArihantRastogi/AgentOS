"""App definition models (agentos/v1 kind: App)."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, model_validator


class ServiceKind(str, Enum):
    ORCHESTRATOR = "orchestrator"
    SERVICE = "service"
    TOOL = "tool"


class ScalingStrategy(str, Enum):
    STATIC = "static"
    THRESHOLD = "threshold"
    REQUEST_RATE = "request_rate"
    IDLE_SCALE_DOWN = "idle_scale_down"


class ScalingSpec(BaseModel):
    min: int = 1
    max: int = 3
    initial: int = 1
    strategy: ScalingStrategy = ScalingStrategy.STATIC

    @model_validator(mode="after")
    def validate_bounds(self) -> ScalingSpec:
        if not (self.min <= self.initial <= self.max):
            raise ValueError(f"scaling requires min <= initial <= max, got {self.min}/{self.initial}/{self.max}")
        return self


class LoadBalancingSpec(BaseModel):
    strategy: str = "round_robin"
    weights: dict[str, float] = Field(default_factory=dict)
    key: str | None = None


class CapabilitySpec(BaseModel):
    name: str
    description: str = ""
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)


class ServiceUnitSpec(BaseModel):
    name: str
    module: str = ""
    kind: ServiceKind = ServiceKind.SERVICE
    scaling: ScalingSpec = Field(default_factory=ScalingSpec)
    load_balancing: LoadBalancingSpec = Field(default_factory=LoadBalancingSpec, alias="loadBalancing")
    invokes: list[str] = Field(default_factory=list)
    capabilities: list[CapabilitySpec] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class GatewayRouteSpec(BaseModel):
    path: str
    method: str = "POST"
    orchestrator: str
    capability: str


class ResourceProfile(BaseModel):
    cpu: str = "0.25"
    memory: str = "128Mi"


class AppMetadata(BaseModel):
    name: str
    version: str
    description: str = ""


class AppSpec(BaseModel):
    orchestrators: list[ServiceUnitSpec] = Field(default_factory=list)
    services: list[ServiceUnitSpec] = Field(default_factory=list)
    tools: list[ServiceUnitSpec] = Field(default_factory=list)
    gateway: dict[str, Any] = Field(default_factory=dict)
    resources: dict[str, ResourceProfile] = Field(default_factory=dict)
    scaling_policy: dict[str, Any] = Field(default_factory=dict, alias="scalingPolicy")

    model_config = {"populate_by_name": True}

    def all_units(self) -> list[ServiceUnitSpec]:
        units: list[ServiceUnitSpec] = []
        for o in self.orchestrators:
            units.append(o.model_copy(update={"kind": ServiceKind.ORCHESTRATOR}))
        for s in self.services:
            units.append(s.model_copy(update={"kind": ServiceKind.SERVICE}))
        for t in self.tools:
            units.append(t.model_copy(update={"kind": ServiceKind.TOOL}))
        return units


class AppDefinition(BaseModel):
    api_version: str = Field(alias="apiVersion", default="agentos/v1")
    kind: str = "App"
    metadata: AppMetadata
    spec: AppSpec

    model_config = {"populate_by_name": True}

    @property
    def full_name(self) -> str:
        return f"{self.metadata.name}:{self.metadata.version}"

    def gateway_routes(self) -> list[GatewayRouteSpec]:
        routes = self.spec.gateway.get("routes", [])
        return [GatewayRouteSpec.model_validate(r) for r in routes]
