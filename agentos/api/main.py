"""AgentOS control-plane REST API."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError

from agentos.apps.parser import parse_app_yaml
from agentos.apps.validator import AppValidationError, validate_app
from agentos.platform.bootstrap import Platform
from agentos.registry.resource_registry import AppNotFoundError, DuplicateAppError

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="AgentOS Control Plane", version="0.3.0")
platform = Platform()


@app.on_event("startup")
async def startup():
    await platform.ensure_local_node()


if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ValidateYamlRequest(BaseModel):
    yaml: str


class SpawnInstanceRequest(BaseModel):
    label: str


@app.get("/")
async def ui():
    index = STATIC_DIR / "index.html"
    if not index.exists():
        raise HTTPException(status_code=404, detail="UI not found")
    return FileResponse(index)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "agentos-control-plane",
        "apps": len(platform.registry.list_apps()),
        "instances": len(platform.registry.list_instances()),
        "nodes": len(platform.registry.list_nodes()),
    }


@app.post("/instances/{instance_id}/{path:path}")
async def gateway_post(instance_id: str, path: str, request: Request):
    norm = path if path.startswith("/") else f"/{path}"
    body = {}
    raw = await request.body()
    if raw:
        import json
        body = json.loads(raw)
    if not isinstance(body, dict):
        body = {"data": body}
    try:
        return await platform.gateway.handle_request(instance_id, norm, "POST", body)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/instances/{instance_id}/routes")
async def gateway_list_routes(instance_id: str):
    try:
        platform.registry.get_instance(instance_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return [r.model_dump() for r in platform.registry.list_routes(instance_id)]


@app.post("/apps/upload")
async def upload_app(file: UploadFile = File(...)):
    try:
        data = await file.read()
        record = platform.packaging.upload_bytes(data, file.filename or "app.zip")
        app_def = record.definition
        return {
            "name": app_def.metadata.name,
            "version": app_def.metadata.version,
            "services": [u.name for u in app_def.spec.all_units()],
        }
    except DuplicateAppError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/apps/load")
async def load_app_from_path(path: str):
    """Load app from directory path (dev/testing)."""
    try:
        return await platform.load_app_dir(Path(path))
    except DuplicateAppError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/apps")
async def list_apps():
    return [
        {
            "name": r.definition.metadata.name,
            "version": r.definition.metadata.version,
            "units": [u.name for u in r.definition.spec.all_units()],
        }
        for r in platform.registry.list_apps()
    ]


@app.post("/apps/{name}/{version}/instances")
async def spawn_instance(name: str, version: str, req: SpawnInstanceRequest):
    try:
        return await platform.instances.spawn(name, version, req.label)
    except AppNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/instances")
async def list_instances():
    return platform.instances.list_instances()


@app.delete("/instances/{instance_id}")
async def stop_instance(instance_id: str):
    try:
        return await platform.instances.stop(instance_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/resources/nodes")
async def list_nodes():
    return [n.model_dump() for n in platform.registry.list_nodes()]


@app.post("/allocator/reconcile")
async def reconcile_allocator():
    return await platform.allocator.reconcile_all()


@app.post("/apps/validate")
async def validate_app_yaml(req: ValidateYamlRequest):
    try:
        app_def = parse_app_yaml(req.yaml)
        validate_app(app_def)
        return {"valid": True, "name": app_def.metadata.name, "version": app_def.metadata.version}
    except (AppValidationError, ValidationError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
