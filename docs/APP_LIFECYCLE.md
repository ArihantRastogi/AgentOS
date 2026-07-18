# App Lifecycle

How an app moves through the AgentOS platform — what happens, where, and who triggers it.

## Actors

| Actor | Triggers |
|-------|----------|
| **Developer** | Uploads zip, writes handlers + `app.yaml` |
| **Operator** | Spawns/stops **AppInstances** (manual only) |
| **Platform** | Validates, stores, loads handlers, routes HTTP, scales **service replicas** (automatic) |

## States

```
AppDefinition (immutable blueprint)
    └── AppInstance (runtime boundary, manual spawn)
            └── Service replicas (orchestrator / service / tool, auto-scaled)
```

## Phase 1 — Register app (upload)

**Trigger:** `POST /apps/upload` or `agentos app load`

**Where:** [`agentos/platform/packaging.py`](../agentos/platform/packaging.py)

1. Zip extracted; `find_app_root()` locates `app.yaml` (root or single nested folder)
2. [`validate_app()`](../agentos/apps/validator.py) — scaling bounds, `invokes` graph, gateway routes
3. Bundle copied to storage (`agentos-apps/{name}/{version}/`)
4. [`AppDefinitionRecord`](../agentos/registry/resource_registry.py) written to registry

**Result:** Blueprint registered. **Zero instances, zero running handlers.**

## Phase 2 — Spawn instance (manual)

**Trigger:** `POST /apps/{name}/{version}/instances` or `agentos instance spawn`

**Where:** [`agentos/instances/manager.py`](../agentos/instances/manager.py)

1. Create `AppInstanceRecord` (label = instance id, e.g. `prod`)
2. Build `ServiceRecord` per orchestrator/service/tool from `app.yaml`
3. Register gateway `RouteRecord`s for this instance
4. [`load_handlers_from_dir()`](../sdk/agentos_sdk/runtime.py) — import handler modules
5. [`LocalDispatcher.register_instance()`](../agentos/platform/dispatch.py) — map `(service, capability)` → callable
6. For each service: [`ResourceLifecycle.reconcile()`](../agentos/platform/lifecycle.py) to `scaling.initial` replicas on fleet nodes

**Result:** Instance **running**. APIs live at `/instances/{label}{path}`.

## Phase 3 — Handle request

**Trigger:** `POST /instances/prod/v1/process`

**Where:** [`agentos/gateway/service.py`](../agentos/gateway/service.py) + [`agentos/platform/dispatch.py`](../agentos/platform/dispatch.py)

```mermaid
sequenceDiagram
    participant Client
    participant Gateway
    participant LB as LoadBalancer
    participant Dispatch as LocalDispatcher
    participant Orch as Orchestrator handler
    participant Tool as Tool handler

    Client->>Gateway: POST /instances/prod/v1/process
    Gateway->>LB: select orchestrator replica
    Gateway->>Dispatch: call(prod, main, process, payload)
    Dispatch->>Orch: run handler
    Orch->>Dispatch: ctx.call(transformer, ...)
    Dispatch->>Orch: ...
    Orch->>Dispatch: ctx.call(uppercase, ...)
    Dispatch->>Tool: run tool handler
    Tool-->>Orch: result
    Orch-->>Client: JSON response
```

Developers use `ServiceContext.call()` — never Kafka or HTTP between services.

## Phase 4 — Auto-scale services (automatic)

**Trigger:** `POST /allocator/reconcile` (or future background loop)

**Where:** [`agentos/allocator/service.py`](../agentos/allocator/service.py)

1. For each service in each running instance, evaluate scaling strategy
2. Desired count clamped to `[min, max]` from `app.yaml`
3. `ResourceLifecycle` starts/stops virtual replicas on fleet nodes

**AppInstances are never auto-spawned.** Only service replica counts change.

## Phase 5 — Stop instance (manual)

**Trigger:** `DELETE /instances/{id}`

1. Stop all replicas via `ResourceLifecycle`
2. Unregister handlers from `LocalDispatcher`
3. Delete instance, routes, replica records from registry

AppDefinition remains — can spawn again.

## Config surface

Everything tunable by the developer is in **`app.yaml`** in the zip:

- `scaling.min` / `max` / `initial` / `strategy` per unit
- `loadBalancing.strategy` per unit
- `gateway.routes` — external REST paths
- `invokes` — allowed inter-service call graph

Platform internals (registry, scheduler, drivers) are operator concerns.
