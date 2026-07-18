# AgentOS — Agent Deployment Platform

> **Deploy, orchestrate, and scale AI agents on your own infrastructure. Bring your own LLM.**

---

## 1. North Star

AgentOS is a self-hostable **agent deployment platform** — the control plane and runtime for running multi-agent AI systems at scale. Developers define agents from a standard template, register them in a central registry, and deploy them as Docker pods scheduled across simulated machine nodes. Agents communicate over a Kafka-native messaging fabric; workflows compose agents into pipelines orchestrated by a DAG runner.

AgentOS does **not** host language models. Users supply their own LLM provider credentials (OpenAI, Anthropic, Groq, or any OpenAI-compatible endpoint). The platform manages secrets, injects them into agent pods, and provides a provider-agnostic adapter inside the agent template.

The golden bar: a developer can clone the repo, run `make up && make test`, deploy a multi-agent pipeline from the template library, and observe every task flow through Kafka — with full test coverage and no manual smoke-testing required.

---

## 2. Non-Goals

| Out of scope | Why |
|---|---|
| LLM hosting or inference serving | Users bring their own API keys and endpoints |
| Model training, fine-tuning, or evaluation | AgentOS is a deployment/runtime platform, not an ML platform |
| General-purpose PaaS (databases, web apps, cron) | AgentOS runs agents only |
| Multi-datacenter / real cloud provisioning | Single-host simulation using Docker; nodes are virtual |
| Agent authoring IDE or visual builder | Agents are code + manifest; use your own editor |
| Persistent agent memory / vector stores | Agents may use external tools; platform provides transport and lifecycle only |

---

## 3. Personas

### Platform Operator
Runs the AgentOS control plane. Starts Kafka, the registry, lifecycle manager, and scheduler. Monitors pod health, scales agent replicas, rotates secrets. Uses the `agentos` CLI and REST API.

### Agent Developer
Authors agents using the standard template library. Writes handler logic, declares capabilities in a manifest, packages as a Docker image, and publishes to the registry. Tests locally with the platform's test harness.

### App Builder
Composes multiple registered agents into a workflow (pipeline/DAG). Defines routing rules, error handling, and retry policies. Runs end-to-end pipelines without caring about individual pod placement.

### End User
Triggers a deployed workflow (via CLI or API) and receives results. Inspects task traces and session state. Does not manage infrastructure.

---

## 4. Core Concepts

| Term | Definition |
|---|---|
| **Agent** | A deployable unit of AI logic: a Docker container running handler code that consumes tasks from Kafka and produces results. |
| **Template** | A scaffold in `templates/` that every agent extends. Provides entrypoint, health check, config loading, LLM adapter hook, and Kafka consumer/producer wiring. |
| **Manifest** | YAML file declaring an agent's name, version, capabilities, resource requirements, secrets, and Docker image reference. |
| **Capability** | A named operation an agent exposes (e.g. `classify`, `summarize`). Maps to a Kafka topic. |
| **Pod** | A running Docker container instance of an agent. |
| **Node** | A simulated machine with CPU/memory capacity. The scheduler places pods onto nodes. |
| **Deployment** | A desired state: agent X at N replicas on the cluster. The lifecycle manager reconciles actual state to match. |
| **Replica** | One pod instance within a deployment. Load balancer distributes tasks across replicas via Kafka consumer groups. |
| **Registry** | Central store of agent definitions, versions, manifests, and template references. |
| **Workflow / Pipeline** | A DAG of agent capabilities orchestrated by the workflow runner. Edges define task routing. |
| **Task** | A unit of work: a message on a Kafka topic with a typed payload, correlation ID, and reply topic. |
| **Topic** | A Kafka topic. Naming convention: `agentos.tasks.<agent>.<capability>` for requests, `agentos.replies.<correlation_id>` for responses. |

---

## 5. Functional Requirements

### 5.1 Agent Registry & Template Library

- FR-R01: The system shall maintain a registry of agent definitions, each identified by name and version.
- FR-R02: The system shall validate agent manifests against a JSON Schema before registration.
- FR-R03: The system shall store and serve template scaffolds from `templates/base/`.
- FR-R04: The system shall list, search, and retrieve registered agents by name, version, or capability.
- FR-R05: The system shall reject duplicate name+version registrations.
- FR-R06: The system shall expose registry operations via REST API and CLI.

### 5.2 Lifecycle Manager

- FR-L01: The system shall accept a desired deployment spec (agent, replicas, config) and reconcile running pods to match.
- FR-L02: The system shall start, stop, and restart agent pods via the Docker SDK.
- FR-L03: The system shall scale deployments up and down by adjusting replica count.
- FR-L04: The system shall detect unhealthy pods (failed health checks) and restart them automatically.
- FR-L05: The system shall support rollback to a previous agent version.
- FR-L06: The system shall report deployment status: desired vs actual replica count, pod states, last error.

### 5.3 Scheduler / Pod Allocator

- FR-S01: The system shall model virtual nodes with configurable CPU and memory capacity.
- FR-S02: The system shall place agent pods onto nodes using a bin-packing algorithm respecting resource requests in the manifest.
- FR-S03: The system shall refuse placement when no node has sufficient capacity.
- FR-S04: The system shall reschedule pods when a node becomes unavailable.
- FR-S05: The system shall expose node and pod placement state via API.

### 5.4 Load Balancer

- FR-LB01: The system shall distribute incoming tasks across all healthy replicas of a target agent.
- FR-LB02: The system shall use Kafka consumer groups as the primary load-balancing mechanism.
- FR-LB03: The system shall support round-robin and least-loaded routing policies.
- FR-LB04: The system shall exclude unhealthy replicas from the routing pool.

### 5.5 Kafka Messaging Fabric

- FR-M01: All inter-agent communication shall occur over Kafka topics; no direct HTTP between agents.
- FR-M02: Every task message shall carry a correlation ID, reply topic, capability name, and typed payload.
- FR-M03: The system shall support request/reply patterns with configurable timeouts.
- FR-M04: The system shall retry failed message delivery up to N times with exponential backoff.
- FR-M05: The system shall route permanently failed messages to a dead-letter topic.
- FR-M06: The system shall serialize/deserialize messages using a versioned envelope schema (JSON).

### 5.6 BYO-LLM & Secrets

- FR-SEC01: The system shall accept LLM provider credentials (API key + base URL + model name) scoped to an agent or deployment.
- FR-SEC02: The system shall inject credentials into agent pods as environment variables at deploy time.
- FR-SEC03: The system shall never log or expose secret values in API responses or task traces.
- FR-SEC04: The agent template shall provide a provider-agnostic LLM adapter supporting OpenAI-compatible APIs.

### 5.7 Workflow Orchestrator

- FR-O01: The system shall accept workflow definitions as DAGs of agent capabilities with conditional edges.
- FR-O02: The system shall execute workflows by publishing tasks to Kafka and awaiting replies.
- FR-O03: The system shall accumulate workflow state (inputs, intermediate results, errors) per session.
- FR-O04: The system shall support routing decisions based on task results (e.g. category → next agent).
- FR-O05: The system shall terminate workflows on unrecoverable errors or completion.

### 5.8 Observability

- FR-OBS01: The system shall emit structured JSON logs from all control-plane services and agent pods.
- FR-OBS02: The system shall record task traces: publish time, consume time, handler duration, reply time.
- FR-OBS03: The system shall expose pod health, deployment status, and active workflow sessions via REST API.
- FR-OBS04: The system shall retain session state for completed workflows for inspection.

### 5.9 Control API & CLI

- FR-CLI01: The `agentos` CLI shall support: `deploy`, `scale`, `stop`, `status`, `logs`, `run-workflow`, `registry list/push`.
- FR-CLI02: The REST API shall mirror all CLI operations for programmatic access.
- FR-CLI03: The system shall provide a health endpoint for each control-plane service.

### 5.10 Testing & Quality

- FR-T01: Every subsystem shall ship with automated tests (unit, integration, or e2e as appropriate).
- FR-T02: CI shall run the full test suite on every change; merges require green CI.
- FR-T03: Integration tests shall use real Kafka (Redpanda via testcontainers) and real Docker containers.
- FR-T04: LLM provider calls shall be mocked in all automated tests; no real API keys in CI.
- FR-T05: E2E tests shall deploy multiple agent replicas and verify load-balanced task distribution.
- FR-T06: Core platform code shall maintain 80%+ test coverage.

---

## 6. Architecture

### 6.1 Control Plane vs Data Plane

```mermaid
flowchart TB
    subgraph controlPlane [Control Plane]
        Registry[Agent Registry]
        Lifecycle[Lifecycle Manager]
        Scheduler[Scheduler]
        Secrets[Secrets Manager]
        API[Control API + CLI]
    end

    subgraph dataPlane [Data Plane]
        Kafka[(Kafka / Redpanda)]
        Orchestrator[Workflow Orchestrator]
        LB[Load Balancer]

        subgraph nodeA [Node A]
            podA1[Agent Pod]
            podA2[Agent Pod]
        end
        subgraph nodeB [Node B]
            podB1[Agent Pod]
        end
    end

    Dev[Agent Developer] -->|"register agent"| Registry
    Registry --> Lifecycle
    Lifecycle -->|"schedule pods"| Scheduler
    Scheduler --> nodeA
    Scheduler --> nodeB
    Secrets -->|"inject creds"| podA1
    Secrets -->|"inject creds"| podB1

    AppBuilder[App Builder] -->|"run workflow"| Orchestrator
    Orchestrator -->|"publish task"| Kafka
    Kafka --> LB
    LB --> podA1
    LB --> podA2
    LB --> podB1
    podA1 -->|"reply"| Kafka
    Kafka --> Orchestrator
```

### 6.2 Task Lifecycle

```mermaid
sequenceDiagram
    participant Orch as Orchestrator
    participant Kafka as Kafka
    participant LB as LoadBalancer
    participant Pod as AgentPod
    participant LLM as BYO_LLM

    Orch->>Kafka: publish task (capability, payload, correlation_id)
    Kafka->>LB: consumer group picks message
    LB->>Pod: deliver to replica
    Pod->>LLM: invoke (via injected secret)
    LLM-->>Pod: response
    Pod->>Kafka: publish reply (correlation_id, result)
    Kafka->>Orch: deliver reply
    Orch->>Orch: update workflow state, route next
```

### 6.3 Deployment Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending: deploy requested
    Pending --> Scheduling: manifest validated
    Scheduling --> Running: pods placed on nodes
    Running --> Scaling: scale up/down
    Scaling --> Running: replicas adjusted
    Running --> Unhealthy: health check fails
    Unhealthy --> Running: pod restarted
    Running --> Stopped: stop requested
    Stopped --> [*]
```

---

## 7. Kafka Message Contract

### 7.1 Topic Taxonomy

| Pattern | Purpose | Example |
|---|---|---|
| `agentos.tasks.<agent>.<capability>` | Task requests to an agent capability | `agentos.tasks.summarizer.summarize` |
| `agentos.replies` | Task replies (routed by correlation_id header) | single shared reply topic |
| `agentos.dlq` | Dead-letter queue for failed messages | `agentos.dlq` |
| `agentos.control.lifecycle` | Lifecycle events (deploy, stop, health) | internal control topic |
| `agentos.control.registry` | Registry change events | internal control topic |

### 7.2 Message Envelope

Every Kafka message uses this envelope:

```json
{
  "envelope_version": "1.0",
  "message_id": "msg_<uuid>",
  "correlation_id": "corr_<uuid>",
  "timestamp": "2026-07-02T10:00:00Z",
  "source": "orchestrator",
  "target": {
    "agent": "summarizer",
    "capability": "summarize"
  },
  "reply_to": "agentos.replies",
  "payload": { },
  "headers": {
    "timeout_ms": 30000,
    "retry_count": 0,
    "max_retries": 3
  }
}
```

### 7.3 Reply Envelope

```json
{
  "envelope_version": "1.0",
  "message_id": "msg_<uuid>",
  "correlation_id": "corr_<uuid>",
  "timestamp": "2026-07-02T10:00:01Z",
  "source": "summarizer",
  "status": "completed",
  "payload": { },
  "error": null
}
```

Status values: `completed`, `failed`, `timeout`.

### 7.4 Load Balancing via Consumer Groups

Each agent deployment creates a Kafka consumer group named `agentos.<agent>.<deployment_id>`. All replicas join the same group; Kafka partitions tasks across group members. Adding replicas automatically increases parallelism.

---

## 8. Standard Agent Template

Every agent in AgentOS extends `templates/base/`. The template provides:

### 8.1 Directory Structure

```
my-agent/
├── manifest.yaml       # agent definition (required)
├── Dockerfile          # container build (required)
├── agent/
│   ├── __init__.py
│   ├── main.py         # entrypoint: starts Kafka consumer loop
│   ├── handlers.py     # capability handler functions
│   └── config.py       # loads env/config injected by platform
├── tests/
│   ├── test_handlers.py
│   └── test_integration.py
└── requirements.txt
```

### 8.2 Manifest Schema

```yaml
apiVersion: agentos/v1
kind: Agent
metadata:
  name: summarizer
  version: "1.0.0"
  description: "Summarizes text documents"
spec:
  capabilities:
    - name: summarize
      description: "Produce a concise summary of input text"
      input_schema:
        type: object
        properties:
          text: { type: string }
        required: [text]
      output_schema:
        type: object
        properties:
          summary: { type: string }
  resources:
    cpu: "0.5"
    memory: "256Mi"
  secrets:
    - LLM_API_KEY
    - LLM_BASE_URL
    - LLM_MODEL
  image: "summarizer:1.0.0"
  healthcheck:
    interval_seconds: 10
    timeout_seconds: 5
```

### 8.3 Handler Contract

Each capability maps to an async handler function:

```python
async def summarize(payload: dict, llm: LLMAdapter) -> dict:
    text = payload["text"]
    summary = await llm.complete(f"Summarize: {text}")
    return {"summary": summary}
```

The template's `main.py` wires handlers to Kafka topics, manages the consumer loop, and handles reply publishing.

### 8.4 LLM Adapter

The template includes a provider-agnostic adapter:

```python
class LLMAdapter:
    def __init__(self, api_key: str, base_url: str, model: str): ...
    async def complete(self, prompt: str, **kwargs) -> str: ...
```

Reads `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` from environment (injected by the secrets manager at deploy time). Works with any OpenAI-compatible API.

---

## 9. Testing Strategy

### 9.1 Test Pyramid

| Layer | Location | Scope | External deps |
|---|---|---|---|
| Unit | `tests/unit/` | Envelope serialization, manifest validation, scheduler logic, routing | None |
| Integration | `tests/integration/` | Kafka round-trip, registry CRUD, lifecycle deploy/stop | Redpanda (testcontainers), Docker |
| E2E | `tests/e2e/` | Full platform bootstrap, multi-agent pipeline, load balancing | docker compose up |

### 9.2 Multi-Agent Test Harness

Platform tests programmatically deploy N agent replicas and send concurrent tasks to verify:
- Tasks distribute across replicas (no single-replica bottleneck)
- Failed replica is excluded from routing pool
- Workflow completes end-to-end with 2+ different agent types

### 9.3 CI Gates

- `pytest` with `--cov=agentos --cov-fail-under=80`
- Integration tests run via `docker compose --profile test up`
- No merge without green CI
- LLM calls always mocked; real Kafka and Docker in integration/e2e

---

## 10. Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| Messaging | Kafka (Redpanda for local/dev) |
| Container runtime | Docker (via Docker SDK) |
| Control plane API | FastAPI + Uvicorn |
| Workflow engine | LangGraph (DAG runner) |
| Data models | Pydantic v2 |
| CLI | Click + Rich |
| Testing | pytest, pytest-asyncio, testcontainers, pytest-cov |
| CI | GitHub Actions |
| Serialization | JSON (message envelopes), YAML (manifests) |

---

## 11. Success Criteria

AgentOS is a golden standalone project when:

1. **One-command bootstrap**: `make up` starts Redpanda + control plane; `make test` runs the full suite green.
2. **Template works**: A developer can scaffold a new agent from `templates/base/`, implement one handler, and deploy it in under 5 minutes.
3. **Multi-agent pipeline**: An example app with 2+ agents runs end-to-end via `agentos run-workflow`.
4. **Load balancing verified**: E2E test deploys 3 replicas and confirms task distribution.
5. **BYO-LLM**: Agent calls a mocked LLM provider; secrets injected at deploy time, never logged.
6. **80%+ coverage**: Core `agentos/` package meets coverage threshold in CI.
7. **Documentation**: README quickstart, this vision doc, and inline API docs are complete and accurate.

---

## 12. Repository Layout

```
agentos/
├── agentos/                      # platform core
│   ├── registry/               # agent registry + manifest validation
│   ├── lifecycle/              # deployment reconcile loop
│   ├── scheduler/              # pod placement on virtual nodes
│   ├── loadbalancer/           # task routing across replicas
│   ├── messaging/              # Kafka fabric + envelope schema
│   ├── secrets/                # BYO-LLM credential management
│   ├── orchestrator/           # workflow DAG runner
│   └── cli/                    # agentos CLI + REST API
├── templates/
│   ├── base/                   # standard agent scaffold
│   └── examples/               # reference multi-agent apps
├── tests/
│   ├── unit/
│   ├── integration/
│   └── e2e/
├── deploy/
│   ├── docker-compose.yml      # Redpanda + control plane
│   └── Dockerfile.control      # control plane image
├── docs/
│   └── VISION.md               # this document
├── pyproject.toml
├── Makefile
└── README.md
```
