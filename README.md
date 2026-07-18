# AgentOS

[![CI](https://github.com/ArihantRastogi/agentos/actions/workflows/ci.yml/badge.svg)](https://github.com/ArihantRastogi/agentos/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Coverage](https://img.shields.io/badge/coverage-80%25%2B-brightgreen)
![Kafka](https://img.shields.io/badge/messaging-Kafka%2FRedpanda-231F20)

> **Self-hostable agent deployment platform** — the control plane and runtime for
> running multi-agent AI systems at scale. Package apps as a zip, spawn isolated
> instances, auto-scale services across a multi-node fleet, and route every task
> over a Kafka-native messaging fabric. **Bring your own LLM.**

AgentOS separates a **control plane** (registry, packaging, instance manager,
scheduler, resource allocator, secrets) from a **data plane** (Kafka fabric,
workflow orchestrator, load balancer, agent pods). Developers ship apps with the
lightweight `agentos-sdk`; operators onboard machines via pluggable runtime drivers
(Docker today, SSH next) and monitor everything from an ops console.

- **Upload is not deploy** — uploading a zip registers an immutable `AppDefinition`; nothing runs until an operator explicitly spawns an `AppInstance`.
- **Services auto-scale** within `min`/`max` via pluggable scaling strategies; **instances stay stable**.
- **Kafka-native** request/reply with correlation IDs, retries, and dead-letter queues; load balancing via consumer groups.
- **BYO-LLM** — provider-agnostic adapter; secrets injected at deploy time, never logged.
- **Tested end-to-end** — unit, integration (real Redpanda + Docker via testcontainers), and e2e, with 80%+ coverage enforced in CI.

### Documentation

- [Vision & requirements](docs/VISION.md) — north star, functional requirements, message contract, agent template.
- [Architecture plan](docs/ARCHITECTURE_PLAN.md) — App/AppInstance/Service model, resource fleet, runtime drivers.
- [App lifecycle](docs/APP_LIFECYCLE.md) — the full upload → spawn → run → scale → stop flow.

## Quickstart

```bash
pip install -e ".[dev]"
make test

# Control plane (stop existing container if port 8090 in use: make down)
uvicorn agentos.api.main:app --host 0.0.0.0 --port 8090

# Dev portal: upload zip → spawn instance → test API
open http://localhost:8090

# Or CLI:
agentos app load templates/examples/text-pipeline
agentos instance spawn text-pipeline 1.0.0 --label demo
curl -X POST http://localhost:8090/instances/demo/v1/process \
  -H 'Content-Type: application/json' -d '{"text": "hello"}'
```

## App lifecycle (summary)

```
Upload zip  →  AppDefinition (blueprint only, nothing runs)
     ↓
Spawn instance (manual)  →  AppInstance + handlers loaded + gateway routes
     ↓
HTTP /instances/{id}/...  →  Gateway → Orchestrator → ctx.call() → Services/Tools
     ↓
ResourceAllocator  →  auto scale service replicas within min/max
     ↓
Stop instance (manual)  →  teardown
```

**Upload is not deploy.** Only spawning an instance starts runnable code.

## Sample apps

| App | Units | API |
|-----|-------|-----|
| `text-pipeline` | orchestrator + 2 services + 2 tools | `POST /instances/{id}/v1/process` |
| `data-workbench` | orchestrator + 2 services + 2 tools | `POST /instances/{id}/v1/run` |

## CLI

```bash
agentos validate templates/examples/text-pipeline/app.yaml
agentos app load templates/examples/text-pipeline
agentos app list
agentos instance spawn text-pipeline 1.0.0 --label prod
agentos instance list
agentos instance stop prod
agentos health
```

## Docker

```bash
make up        # control plane only on :8090
make bootstrap # load sample apps
make down
```

## Tests

```bash
make test
pytest tests/integration/test_platform_e2e.py -v
```
