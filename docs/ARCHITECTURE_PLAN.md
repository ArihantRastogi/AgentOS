# AgentOS Platform/App Decoupling — Architecture Plan

> Evolve AgentOS into a two-layer platform: developers ship zip apps; operators manually spawn AppInstances; services auto-scale within min/max; workloads run on a generic multi-device resource fleet (SSH, Docker, future drivers) managed by ResourceSetup + ResourceLifecycle.

---

## Goal

Developers **package an App as a zip** using **`agentos-sdk` only**. Operators **manually spawn AppInstances**; **services** auto-scale within `min`/`max`; **workloads** land on a **multi-device resource fleet** onboarded via SSH or local Docker — all managed by **ResourceSetup** + **ResourceLifecycle**, invisible to app authors.

---

## Manual vs Automatic Lifecycle

A clean separation of control — instances are intentional; service resources are dynamic.

| Entity | Created by | Resource assignment | Stopped by |
|--------|------------|---------------------|------------|
| **AppDefinition** | Developer upload (`POST /apps/upload`) | None (immutable blueprint) | Delete definition (only if no instances) |
| **AppInstance** | **Manual spawn only** (`POST .../instances`) | Boots all services at `initial` once | **Manual** stop/delete |
| **Service replicas** | Spawned with instance; then platform-managed | **Automatic** assign/deassign via **scaling strategies** within `[min, max]` | Deassigned by allocator; never below `min` while instance runs |

**AppInstances are never auto-spawned.** Uploading a zip registers the definition only — zero pods, zero instances. An operator (or developer via CLI/UI) explicitly spawns each instance (prod, staging, demo). Spawning is a deliberate act, not a side effect of upload or traffic.

**Services are the unit of automatic resource management.** Once an instance exists, the platform **ResourceAllocator** continuously reconciles each service's replica count:

```mermaid
flowchart LR
    subgraph manual [Manual - Operator]
        Upload[Upload zip]
        Spawn[Spawn instance]
        StopInst[Stop instance]
    end

    subgraph automatic [Automatic - Platform]
        Alloc[ResourceAllocator]
        LB[LoadBalancer]
        Sched[Scheduler]
    end

    Upload --> AppDef[AppDefinition]
    Spawn --> AppInst[AppInstance]
    AppInst --> Alloc
    Alloc -->|"assign/deassign replica"| ResLC[ResourceLifecycle]
    ResLC --> Sched
    Sched -->|"bin-pack across fleet"| Reg[ResourceRegistry]
    LB -->|"route request"| AppInst
```

Two strategy layers apply **only to services** (not instances):

| Strategy type | When it runs | Config location |
|---------------|--------------|-----------------|
| **Scaling strategy** | Reconciler loop (~every N seconds) | `spec.*.scaling.strategy` in app.yaml |
| **Load-balancing strategy** | Per incoming request/task | `spec.*.loadBalancing.strategy` in app.yaml |

---

## Generic Resource Fleet (Multi-Device)

**Requirement:** Platform resources must be **generic and device-agnostic** — not hard-wired to local Docker. Many computers can **expose capacity** to the fleet; the platform **sets up**, **places**, and **lifecycle-manages** workloads on them via pluggable access methods (SSH first, others later).

This is **platform infrastructure**, invisible to app developers. Operators manage the fleet; services land on any eligible node.

```mermaid
flowchart TB
    subgraph controlPlane [Control Plane]
        Setup[ResourceSetup]
        ResLC[ResourceLifecycle]
        Sched[Scheduler]
        Alloc[ResourceAllocator]
        Reg[ResourceRegistry]
    end

    subgraph fleet [Resource Fleet - many devices]
        N1[Node laptop - SSH]
        N2[Node server - SSH]
        N3[Node local - Docker]
    end

    subgraph workloads [Workloads per AppInstance]
        W1[replica research-1]
        W2[replica search-2]
    end

    Setup -->|"agentos resource setup"| N1
    Setup -->|"agentos resource setup"| N2
    N1 --> Reg
    N2 --> Reg
    N3 --> Reg
    Alloc --> Sched
    Sched -->|"pick node with capacity"| Reg
    Sched --> ResLC
    ResLC -->|"driver.start_workload"| N1
    ResLC -->|"driver.start_workload"| N2
    ResLC -->|"driver.start_workload"| N3
    W1 -.-> N1
    W2 -.-> N2
```

### Three platform managers (distinct responsibilities)

| Manager | Scope | Trigger | Does |
|---------|-------|---------|------|
| **ResourceSetup** | Physical/logical **nodes** | Operator: `agentos resource add` + `agentos resource setup` | Onboard machine via SSH (or validate local Docker); install `agentos-node` agent, verify Kafka reachability, register capacity |
| **ResourceLifecycle** | **Workloads** on nodes | Called by scheduler/allocator | Start, stop, health-check, drain a service replica on a specific node via the node's **RuntimeDriver** |
| **ResourceAllocator** | **Replica count** per service | Automatic reconciler | Decide *how many* replicas; ResourceLifecycle + scheduler decide *where* |

AppInstance spawn/stop remains manual and sits **above** this layer — it creates the demand; the fleet supplies capacity.

### ResourceNode model

Any device is just a node with capacity + an access spec:

```yaml
# POST /resources/nodes  (operator config, not app.yaml)
apiVersion: agentos/v1
kind: ResourceNode
metadata:
  name: office-server-1
spec:
  capacity:
    cpu: 8
    memory_mib: 16384
  access:
    type: ssh                    # ssh | local_docker | future: k8s, podman_remote
    host: 192.168.1.50
    port: 22
    user: agentos
    auth:
      private_key_ref: node-key-office   # platform secrets store — never logged
  labels: [office, cpu-heavy]            # optional placement hints (future)
  setup:
    python_version: "3.11"
    work_dir: /opt/agentos/workloads
```

| Field | Purpose |
|-------|---------|
| `capacity` | Bin-packing input for scheduler |
| `access` | How platform reaches the machine |
| `labels` | Future placement constraints (e.g. run GPU tools on `gpu` nodes) |
| `setup` | Parameters for first-time bootstrap over SSH |

**Many nodes, one pool.** Scheduler picks any `READY` node where `can_fit(cpu, memory)` across the entire fleet. Local Docker host counts as one node with `access.type: local_docker`.

### RuntimeDriver protocol (pluggable)

The platform never calls Docker directly from lifecycle code — all execution goes through a driver protocol:

```python
class RuntimeDriver(Protocol):
    async def setup(self, node: ResourceNode) -> SetupResult: ...
    async def start_workload(self, node: ResourceNode, spec: WorkloadSpec) -> WorkloadHandle: ...
    async def stop_workload(self, node: ResourceNode, handle: WorkloadHandle) -> None: ...
    async def health_check(self, node: ResourceNode, handle: WorkloadHandle) -> HealthStatus: ...
    async def teardown(self, node: ResourceNode) -> None: ...
```

| Driver | `access.type` | v1 scope |
|--------|---------------|----------|
| **DockerDriver** | `local_docker` | Refactor existing Docker/Podman path; default single-node dev |
| **SSHDriver** | `ssh` | Remote setup + start/stop service process (venv + `agentos-sdk` runtime) over SSH |
| _(future)_ | `k8s`, `podman_remote`, `systemd` | Extension points only — not v1 |

`WorkloadSpec` carries everything a driver needs: image or code ref, env vars, resource request, Kafka bootstrap, instance/service identity. Drivers translate that to containers, remote processes, or future orchestrators.

### ResourceSetup flow (SSH)

1. Operator registers node spec → `ResourceRegistry` (status: `PENDING`).
2. `agentos resource setup office-server-1`:
   - SSH connect using stored key
   - Install Python, create work dir, install `agentos-node` package
   - Verify outbound connectivity to Kafka (Redpanda)
   - Write node identity file; report actual capacity if auto-detect enabled
3. Node status → `READY`; visible in ops console fleet map.

`agentos-node` is a minimal agent on each machine — reports heartbeat + capacity deltas; does **not** run the control plane.

### ResourceLifecycle flow (assign / deassign)

When ResourceAllocator requests +1 replica for `prod/research`:

1. Scheduler selects best-fit **ResourceNode** from registry (bin-pack across fleet).
2. ResourceLifecycle calls `driver.start_workload(node, spec)`.
3. Registry records `ReplicaRecord` with `node_id`, `workload_handle`, health.
4. On scale-down, ResourceLifecycle drains + `stop_workload`; scheduler releases capacity on node.

Unhealthy workloads: ResourceLifecycle restarts on same node or reschedules to another node (future policy; v1 = restart once then mark unhealthy).

### Registry additions for fleet

| Record | Key fields |
|--------|------------|
| `ResourceNodeRecord` | name, capacity, used, access type, status (`pending|ready|unavailable`), labels |
| `ReplicaRecord` | _(extended)_ + `node_id`, `workload_handle`, driver type |

Load balancer and gateway unchanged — they route to **replicas**, not nodes. Nodes are purely a placement concern.

### Ops console fleet view

`/ops/fleet` — map of all nodes: capacity bar, running workloads, SSH reachability, setup status. Separate from `/ops/instances` (app view) and `/dev` (developer upload).

---

## Resource Hierarchy (Clean Terminology)

AgentOS uses a strict three-level model. Names are chosen to match how developers think, not how Kafka works internally.

```mermaid
flowchart TB
    AppDef[AppDefinition - from zip, versioned]
    Inst1[AppInstance prod]
    Inst2[AppInstance staging]
    Orch[Orchestrator main]
    Svc1[Service research]
    Svc2[Service writer]
    Tool1[Tool search]

    AppDef --> Inst1
    AppDef --> Inst2
    Inst1 --> Orch
    Inst1 --> Svc1
    Inst1 --> Svc2
    Inst1 --> Tool1
    Orch -->|"ctx.call"| Svc1
    Orch -->|"ctx.call"| Tool1
    Svc1 -->|"ctx.call"| Tool1
```

| Level | Dev artifact | Role | Runtime |
|-------|--------------|------|---------|
| **App** | `app.yaml` + zip | Top-level bundle; immutable definition (name + version) | Registered on upload; **never runs until instance spawned** |
| **AppInstance** | _(operator-spawned)_ | Isolated runtime copy of an App (prod, staging) | **Manual spawn/stop only**; fixed boundary for all services inside |
| **Service** | `services/*/handlers.py` | General business-logic unit with capabilities | Replicas **auto-assigned/deassigned** between `min` and `max` |
| **Tool** | `tools/*/handlers.py` | Focused, stateless utility (search, calc, API wrapper) | Same as Service — automatic resource management |
| **Orchestrator** | `orchestrator/handlers.py` | Entry-point coordinator; calls Services/Tools via SDK | Same as Service; exposed via gateway |

**Engineering choice:** Orchestrator, Service, and Tool share one **`ServiceSpec`** schema with a `kind` discriminator (`orchestrator | service | tool`). One runtime, one scaling model, one LB model — avoids three parallel code paths.

Internal platform code may still use "agent" / "pod" in module names, but **all developer-facing APIs and docs use App → AppInstance → Service/Tool/Orchestrator**.

---

## Definition vs Instance (Multi-Instance Apps)

**Requirement:** The same App definition can run as **multiple isolated instances**, but each instance is **spawned manually**.

| Concept | Identity | Who creates it | Auto-scaled? |
|---------|----------|----------------|--------------|
| `AppDefinition` | `name:version` from zip | Developer upload | No |
| `AppInstance` | `instance_id` (UUID or user label) | **Operator explicit spawn** | **No — never** |
| Service replicas | `pod_id` within instance | Platform allocator | **Yes — within min/max** |

**Spawn flow (manual only):**
1. Upload zip → registers **AppDefinition** (no pods, no instance).
2. Operator runs `agentos instance spawn research-assistant 1.0.0 --label prod` (or `POST /apps/{name}/{version}/instances`).
3. Platform creates **AppInstance**, bootstraps each service at `scaling.initial` replica count, registers gateway routes.
4. **ResourceAllocator** takes over — assigns/deassigns service replicas from that point forward.

**Stop flow (manual only):** `DELETE /instances/{id}` drains and removes all service pods; instance gone; definition remains.

Multiple manually-spawned instances of the same definition run concurrently with **separate** replica pools, routes, and metrics. Gateway paths are instance-scoped: `POST /instances/{instance_id}/v1/chat`.

Registry keys: `{app_instance_id}/{service_name}` — LB and `ctx.call()` never cross instance boundaries.

---

## Developer Contract: Zip Layout + `app.yaml`

**Zip structure:**

```
my-app.zip
├── app.yaml
├── orchestrator/
│   └── handlers.py          # @orchestrator
├── services/
│   ├── research/handlers.py # @service
│   └── writer/handlers.py
├── tools/
│   └── search/handlers.py   # @tool
└── requirements.txt
```

**`app.yaml`** (single config surface — scaling, LB, gateway, runtime):

```yaml
apiVersion: agentos/v1
kind: App
metadata:
  name: research-assistant
  version: "1.0.0"
spec:
  orchestrators:
    - name: main
      module: orchestrator.handlers
      scaling:
        min: 1
        max: 3
        initial: 1
        strategy: threshold          # scaling strategy (see below)
      loadBalancing:
        strategy: least_loaded       # routing strategy (per request)
      invokes: [research, writer, search]   # allowed callees (validated at deploy)
      capabilities:
        - name: chat
          input_schema: { type: object, properties: { message: { type: string } } }

  services:
    - name: research
      module: services.research.handlers
      scaling:
        min: 2
        max: 10
        initial: 2
        strategy: request_rate
      loadBalancing:
        strategy: weighted
        weights: { "": 1 }
      capabilities:
        - name: analyze
          input_schema: { type: object }

  tools:
    - name: search
      module: tools.search.handlers
      scaling:
        min: 1
        max: 20
        initial: 3
        strategy: idle_scale_down
      loadBalancing:
        strategy: round_robin
      capabilities:
        - name: query
          input_schema: { type: object }

  runtime:
    llm:
      provider: openai
      model: gpt-4o-mini
    messaging:
      timeout_seconds: 30
      max_retries: 3

  gateway:
    routes:
      - path: /v1/chat
        method: POST
        orchestrator: main      # gateway targets orchestrators only
        capability: chat

  resources:
    orchestrator: { cpu: "0.25", memory: "128Mi" }
    service:      { cpu: "0.5",  memory: "256Mi" }
    tool:         { cpu: "0.1",  memory: "64Mi"  }
```

**Scaling rules (platform-enforced, service-level only):**
- `min` <= `initial` <= `max` (validated at upload)
- While an AppInstance is running, lifecycle **never** runs fewer than `min` or more than `max` replicas **per service**
- **ResourceAllocator** assigns/deassigns pods per service using the configured **scaling strategy** — instances themselves are out of scope
- `initial` applies **once** at instance spawn; thereafter the allocator owns desired count

**Scaling strategies** (per service, tunable in app.yaml):

| Strategy | Behavior |
|----------|----------|
| `static` | Hold at `initial` forever (no auto assign/deassign) |
| `threshold` | Scale up when `avg_in_flight_per_replica > threshold`; scale down after cooldown idle |
| `request_rate` | Scale based on tasks/sec vs per-replica capacity target |
| `idle_scale_down` | Aggressively deassign idle replicas toward `min`; slow scale-up |

Global defaults under `spec.scalingPolicy` (thresholds, cooldown seconds); per-service `min`/`max`/`strategy` always override.

---

## SDK Developer Surface

Lightweight **`agentos-sdk`** package — zero Kafka/Docker imports.

```python
from agentos_sdk import orchestrator, service, tool, capability, ServiceContext, llm

@orchestrator("main")
class Main:
    @capability("chat")
    async def chat(self, payload: dict, ctx: ServiceContext) -> dict:
        hits = await ctx.call("search", "query", {"q": payload["message"]})
        analysis = await ctx.call("research", "analyze", {"hits": hits})
        draft = await llm.complete(f"Draft: {analysis}")
        return await ctx.call("writer", "polish", {"text": draft})

@service("research")
class Research:
    @capability("analyze")
    async def analyze(self, payload: dict, ctx: ServiceContext) -> dict:
        ...

@tool("search")
class Search:
    @capability("query")
    async def query(self, payload: dict, ctx: ServiceContext) -> dict:
        ...
```

| SDK symbol | Maps to |
|------------|---------|
| `@orchestrator(name)` | `kind: orchestrator` service |
| `@service(name)` | `kind: service` |
| `@tool(name)` | `kind: tool` |
| `@capability(name)` | registered operation + schema |
| `ServiceContext.call(target, capability, payload)` | registry + LB dispatch within same AppInstance |
| `llm.complete(...)` | BYO-LLM via injected runtime config |

Platform injects env: `AGENTOS_APP_INSTANCE`, `AGENTOS_SERVICE`, `AGENTOS_KIND`, etc. SDK runtime wraps the Kafka consumer loop internally — developers never import messaging.

---

## Two-Package Split

| Package | Audience | Contains |
|---------|----------|----------|
| **`agentos-sdk`** | App developers | Decorators, `ServiceContext`, `llm`, runtime shim |
| **`agentos`** | Operators | Registry, packaging, instances, fleet, allocator, gateway, LB, monitoring |

Sibling `sdk/agentos_sdk/` package; platform imports shared schema types only at compile/validate time.

---

## Platform Architecture

```mermaid
flowchart TB
    subgraph devLayer [Application Layer]
        Zip[app.zip]
        SDK[agentos-sdk]
    end

    subgraph platLayer [Platform Layer]
        Pack[Packaging]
        Reg[ResourceRegistry]
        Inst[Instance Manager - manual spawn only]
        Alloc[ResourceAllocator - service replicas]
        Setup[ResourceSetup]
        ResLC[ResourceLifecycle]
        Sched[Scheduler - multi-node]
        GW[API Gateway]
        LB[LB Strategies]
        Mon[Monitoring]
        Msg[Kafka - internal]
        Drivers[RuntimeDrivers]
    end

    Zip --> Pack
    Pack --> Reg
    Inst --> ResLC
    Inst --> Reg
    Setup --> Drivers
    Setup --> Reg
    Alloc --> ResLC
    Alloc --> Reg
    ResLC --> Sched
    ResLC --> Drivers
    Sched --> Reg
    GW --> LB
    LB --> Reg
    LB --> Msg
    ResLC --> Msg
    Mon --> Reg
    SDK -.->|handlers in pods| Msg
```

### 1. Packaging (`agentos/packaging/`)

- `POST /apps/upload` + `agentos deploy app.zip`
- Validate `app.yaml` (scaling bounds, `invokes` graph, gateway targets orchestrator only)
- Compile to internal `ServiceManifest` records (one per orchestrator/service/tool)
- Build one image per service module via generated Dockerfile
- Register **AppDefinition**; does **not** start pods until instance spawn

### 2. Instance Manager (`agentos/instances/`)

**Manual lifecycle only — no automatic instance creation.**

- `POST /apps/{name}/{version}/instances` — body: `{ "label": "prod" }` → **spawn** instance
- `GET /instances`, `DELETE /instances/{id}` → **stop** instance and all its service pods
- Spawn bootstraps each service at `scaling.initial`; then hands off to ResourceAllocator
- Instance-scoped gateway registration
- CLI: `agentos instance spawn|list|stop`

### 3. Resource Fleet (`agentos/resources/`)

Split into setup vs workload lifecycle:

**ResourceSetup** — node onboarding:
- `POST /resources/nodes`, `POST /resources/nodes/{id}/setup`, `GET /resources/nodes`
- CLI: `agentos resource add`, `agentos resource setup`, `agentos resource list`
- Delegates to `RuntimeDriver.setup()` (SSH bootstrap or local Docker validate)

**ResourceLifecycle** — workload execution:
- `start_workload`, `stop_workload`, `health_check`, `drain`
- Called by scheduler + ResourceAllocator; uses driver for the target node
- Syncs `ReplicaRecord` + node capacity back to ResourceRegistry

**RuntimeDrivers** (`agentos/runtime/drivers/`):
- `DockerDriver` — refactor from existing Docker/Podman code
- `SSHDriver` — asyncssh; remote venv + process management
- Driver registry keyed by `access.type`

**Scheduler** (`agentos/scheduler/`):
- Consume **registered ResourceNodes** instead of synthetic virtual nodes
- Bin-pack workload across entire fleet; refuse if no node fits

### 4. ResourceAllocator (`agentos/allocator/`)

Runs continuously for **each service in each running AppInstance**. Computes desired replica count, then delegates to **scheduler + ResourceLifecycle** to place or remove workloads on fleet nodes:

```
desired = strategy.evaluate(service, metrics)
desired = clamp(desired, service.scaling.min, service.scaling.max)
ResourceLifecycle.reconcile(service, desired)   # assign/deassign via drivers
```

Reads `ReplicaRecord` + metrics from **ResourceRegistry**; writes updated desired/actual counts back. **Never touches AppInstance count or ResourceNode membership.**

On scale-up/down, invokes **ResourceLifecycle** (not drivers directly) to place or remove workloads on fleet nodes.

Global tuning under `spec.scalingPolicy` in app.yaml (thresholds, cooldown seconds); per-service `min`/`max`/`strategy` always win.

### 5. Resource Registry (`agentos/registry/`)

| Record | Key fields |
|--------|------------|
| `AppDefinitionRecord` | name, version, services[], gateway, registered_at |
| `AppInstanceRecord` | instance_id, definition_ref, label, status |
| `ServiceRecord` | instance_id, name, kind, scaling spec, LB policy |
| `ResourceNodeRecord` | name, capacity, used, access, status, labels |
| `ReplicaRecord` | pod_id, instance_id, service, **node_id**, workload_handle, healthy, in_flight |
| `RouteRecord` | instance_id, path, orchestrator, capability |

`ResourceRegistry` facade — **LB, gateway, scheduler, and drivers read/write through here**.

### 6. Load Balancer (`agentos/loadbalancer/`)

Registry-backed, **scoped to `(app_instance_id, service_name)`**:

| Strategy | Config | Behavior |
|----------|--------|----------|
| `round_robin` | — | Cycle through healthy replicas |
| `least_loaded` | — | Pick replica with fewest in-flight tasks |
| `weighted` | `weights` | Weighted random among healthy replicas |
| `random` | — | Uniform random selection |
| `sticky` | `key` | Consistent hash of correlation/session to replica |
| `capability_affinity` | — | Prefer replicas with lowest error rate (from monitoring) |

```python
class LBStrategy(Protocol):
    def select(self, replicas: list[ReplicaRecord], ctx: RouteContext) -> ReplicaRecord | None: ...
```

### 7. API Gateway (`agentos/gateway/`)

- Routes: `/instances/{instance_id}{path}` e.g. `POST /instances/prod/v1/chat`
- Only **orchestrator** capabilities exposed externally (clean security boundary)
- Per-instance OpenAPI at `/instances/{instance_id}/docs`
- Internal service-to-service traffic stays on messaging fabric via `ctx.call()`

### 8. Monitoring (`agentos/monitoring/`)

Decoupled from app development:

| UI | Path | Audience |
|----|------|----------|
| **Dev Portal** | `/dev` | Upload zip, create instances, copy API URLs |
| **Ops Console** | `/ops` | Fleet map (nodes, SSH status), instance replica counts vs min/max, LB decisions, traces |

Ops API: `GET /ops/instances/{id}/services/{name}/scaling` shows `{ min, max, desired, actual, healthy }`.

---

## Request Flow

```mermaid
sequenceDiagram
    participant User
    participant Gateway
    participant LB
    participant Registry
    participant Kafka
    participant OrchPod as OrchestratorPod
    participant ToolPod as ToolPod

    User->>Gateway: POST /instances/prod/v1/chat
    Gateway->>Registry: resolve instance + route
    Gateway->>LB: select orchestrator replica
    LB->>Registry: healthy replicas for prod/main
    Gateway->>Kafka: task
    Kafka->>OrchPod: deliver
    OrchPod->>Kafka: ctx.call search/query
    Kafka->>ToolPod: deliver
    ToolPod-->>OrchPod: reply
    OrchPod-->>Gateway: reply
    Gateway-->>User: JSON
```

---

## Clean Engineering Choices (Summary)

| Decision | Rationale |
|----------|-----------|
| **Definition / Instance split** | Same zip, many deployments — standard PaaS pattern |
| **Unified `ServiceSpec` + `kind`** | One runtime path; orchestrator/tool are roles, not separate infra |
| **`min` / `max` / `initial` in config** | Explicit autoscaling contract; no hidden platform defaults |
| **Gateway → orchestrators only** | Clear external API surface; services/tools are internal |
| **`invokes` graph in app.yaml** | Validates call graph at deploy; prevents orphan references |
| **Instance-scoped registry keys** | Safe multi-tenancy; LB never leaks across instances |
| **RuntimeDriver protocol** | Docker today, SSH next, K8s later — no Docker in core lifecycle |
| **ResourceSetup vs ResourceLifecycle** | Node onboarding != workload execution — clear ops model |
| **Multi-device fleet in registry** | Many computers expose capacity; scheduler bin-packs across all |
| **Compile to internal manifests** | Reuse Kafka/messaging with thin adapter; placement goes through drivers |
| **Manual instance spawn** | Instances are operator intent — upload != deploy |
| **Service-level resource allocation** | Only services get automatic assign/deassign; instances are stable boundaries |
| **Two strategy types** | Scaling strategy (replica count) vs LB strategy (request routing) — both per-service, both in app.yaml |
| **SDK / platform package split** | Developers install kilobytes, not the control plane |

---

## Dev Artefact Templates (`templates/`)

| Template | Purpose |
|----------|---------|
| `templates/app/` | Minimal App zip scaffold (`app.yaml` + folder layout) |
| `templates/orchestrator/` | Orchestrator handler stub |
| `templates/service/` | Service handler stub |
| `templates/tool/` | Tool handler stub |
| `templates/examples/research-assistant/` | Flagship demo: 1 orchestrator, 2 services, 1 tool |

CLI scaffolding: `agentos init app|orchestrator|service|tool`.

---

## File Change Map

| Area | Action |
|------|--------|
| `sdk/agentos_sdk/` | **Create** — orchestrator/service/tool decorators, ServiceContext, llm |
| `agentos/packaging/` | **Create** — zip ingest, compile, build |
| `agentos/instances/` | **Create** — manual AppInstance spawn/stop/delete |
| `agentos/resources/` | **Create** — ResourceSetup + ResourceLifecycle managers |
| `agentos/runtime/drivers/` | **Create** — RuntimeDriver protocol, DockerDriver, SSHDriver |
| `agentos/node/` | **Create** — `agentos-node` remote agent (heartbeat, capacity report) |
| `agentos/allocator/` | **Create** — service ResourceAllocator + scaling strategy plugins |
| `agentos/lifecycle/` | **Refactor** — thin wrapper or merge into ResourceLifecycle |
| `agentos/gateway/` | **Create** — instance-scoped REST + OpenAPI |
| `agentos/monitoring/` | **Create** — metrics, traces, ops API |
| `agentos/registry/models.py` | **Extend** — AppDefinition, AppInstance, Service, ResourceNode, Replica, Route |
| `agentos/registry/store.py` | **Extend** — ResourceRegistry facade |
| `agentos/loadbalancer/` | **Refactor** — instance-scoped strategy plugins |
| `agentos/api/main.py` | **Extend** — upload, instances, gateway mount |
| `agentos/api/static/` | **Split** — dev portal + ops console |
| `agentos/scheduler/` | **Extend** — placement across registered ResourceNodes |
| `templates/` | **Create** — app/orchestrator/service/tool dev artefacts |
| `templates/examples/research-assistant/` | **Create** — demo with multi-instance + fleet e2e |
| `deploy/` | **Update** — local_docker node + optional second node via SSH in demo docs |
| `tests/` | **Extend** — multi-instance, scaling bounds, driver mocks, fleet placement |

---

## Implementation Phases

### Phase 1 — SDK + Schema
- `agentos-sdk` with `@orchestrator`, `@service`, `@tool`, `ServiceContext`, `llm`
- `App` pydantic models: scaling min/max/initial, invokes graph, gateway
- `ResourceNode` model + validation
- Unit tests

### Phase 2 — Packaging + AppDefinition
- Zip upload, compile to internal manifests, image/code bundle
- Register AppDefinition (no instances yet)

### Phase 3 — Generic Resource Fleet
- `RuntimeDriver` protocol + `DockerDriver` (refactor existing)
- `ResourceSetup` + `ResourceLifecycle`
- Scheduler uses registered nodes; local machine as `local_docker` node
- `SSHDriver` + `agentos-node` bootstrap script

### Phase 4 — Manual Instances + Service Allocator
- Instance manager: spawn/stop/delete only
- ResourceAllocator scaling strategies; delegates placement to fleet layer

### Phase 5 — Registry + LB + Gateway + Monitoring
- Full ResourceRegistry; six LB strategies
- Instance-scoped gateway + OpenAPI
- Dev portal + ops console with fleet map

### Phase 6 — Demo + Polish
- `research-assistant` app; optional two-node fleet demo
- E2e: upload → spawn instance → gateway → replicas placed on fleet
- 80%+ coverage gate

---

## Success Criteria

- Same App zip spawnable as **multiple manually-created AppInstances** (prod + staging concurrently)
- **AppInstances are never auto-spawned**; upload registers definition only
- **Services** automatically assign/deassign replicas via **scaling strategies** within **`min` / `max`** from app.yaml
- **Load-balancing strategies** route traffic across healthy service replicas (separate concern from scaling)
- Hierarchy is **App → AppInstance → Orchestrator | Service | Tool**
- Dev artefacts: **app, orchestrator, service, tool** templates + SDK decorators
- Developers never touch Kafka/LB/Docker; operators monitor via `/ops` only
- **Resource fleet** is generic: nodes onboarded via **ResourceSetup** (SSH/local), workloads managed by **ResourceLifecycle** via **RuntimeDrivers**
- **Many computers** can register capacity; scheduler **bin-packs service replicas** across the fleet
- Local dev = one `local_docker` node; production story = N SSH nodes — same code path
