"""Auto-generated REST gateway for app instances."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from agentos.loadbalancer.service import LoadBalancerService
from agentos.platform.dispatch import LocalDispatcher
from agentos.registry.resource_registry import ResourceRegistry


class GatewayService:
    def __init__(
        self,
        registry: ResourceRegistry,
        dispatcher: LocalDispatcher,
        load_balancer: LoadBalancerService,
    ) -> None:
        self.registry = registry
        self.dispatcher = dispatcher
        self.lb = load_balancer

    async def handle_request(
        self,
        instance_id: str,
        path: str,
        method: str,
        payload: dict,
    ) -> dict:
        route = self.registry.find_route(instance_id, path, method)
        if route is None:
            raise HTTPException(status_code=404, detail=f"No route {method} {path}")
        service = self.registry.get_service(instance_id, route.orchestrator)
        replica = self.lb.select_replica(
            instance_id,
            route.orchestrator,
            strategy=service.load_balancing.strategy,
            weights=service.load_balancing.weights or None,
        )
        if replica is None:
            raise HTTPException(status_code=503, detail="No healthy replicas")
        self.registry.record_dispatch(replica.id)
        try:
            result = await self.dispatcher.call(
                instance_id,
                route.orchestrator,
                route.capability,
                payload,
            )
            return result
        finally:
            self.registry.record_complete(replica.id)

    def build_router(self) -> APIRouter:
        router = APIRouter(prefix="/instances")
        gateway = self

        @router.post("/{instance_id}/{path:path}")
        async def post_route(instance_id: str, path: str, request: Request):
            norm = path if path.startswith("/") else f"/{path}"
            body = {}
            raw = await request.body()
            if raw:
                import json
                body = json.loads(raw)
            if not isinstance(body, dict):
                body = {"data": body}
            return await gateway.handle_request(instance_id, norm, "POST", body)

        @router.get("/{instance_id}/routes")
        async def list_routes(instance_id: str):
            try:
                self.registry.get_instance(instance_id)
            except Exception as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            return [r.model_dump() for r in self.registry.list_routes(instance_id)]

        return router
