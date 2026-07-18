"""App definition validation."""

from __future__ import annotations

from agentos.apps.models import AppDefinition, ServiceKind


class AppValidationError(ValueError):
    pass


def validate_app(app: AppDefinition) -> None:
    units = app.spec.all_units()
    if not units:
        raise AppValidationError("App must define at least one orchestrator, service, or tool")

    names = [u.name for u in units]
    if len(names) != len(set(names)):
        raise AppValidationError("Duplicate service names in app definition")

    name_set = set(names)
    for unit in units:
        if not unit.capabilities:
            raise AppValidationError(f"Service '{unit.name}' has no capabilities")
        for callee in unit.invokes:
            if callee not in name_set:
                raise AppValidationError(f"Service '{unit.name}' invokes unknown '{callee}'")

    orch_names = {u.name for u in units if u.kind == ServiceKind.ORCHESTRATOR}
    for route in app.gateway_routes():
        if route.orchestrator not in orch_names:
            raise AppValidationError(
                f"Gateway route targets unknown orchestrator '{route.orchestrator}'"
            )
        orch = next(u for u in units if u.name == route.orchestrator)
        cap_names = {c.name for c in orch.capabilities}
        if route.capability not in cap_names:
            raise AppValidationError(
                f"Gateway route capability '{route.capability}' not on orchestrator '{route.orchestrator}'"
            )
