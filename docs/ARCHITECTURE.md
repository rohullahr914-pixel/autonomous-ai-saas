# Architecture

## System Context

```mermaid
flowchart LR
  User[Browser / API Client] --> Nginx[Nginx Reverse Proxy]
  Nginx --> API[FastAPI API Gateway]
  API --> Postgres[(PostgreSQL + pgvector)]
  API --> Redis[(Redis)]
  API --> AgentSvc[Agent Service]
  Worker[Worker Service] --> Redis
  Worker --> Postgres
  Worker --> AgentCore[Agent Core]
  Scheduler[Scheduler Service] --> Postgres
  Scheduler --> Redis
  API --> Prometheus[Prometheus Metrics]
  Promtail[Promtail] --> Loki[Loki]
  Grafana[Grafana] --> Prometheus
  Grafana --> Loki
```

## Clean Architecture Boundaries

- `apps/*`: service entrypoints and transport adapters.
- `packages/core/models.py`: persistence model.
- `packages/core/schemas.py`: API contracts.
- `packages/core/security.py`: auth, hashing, API keys, encryption.
- `packages/core/agents/*`: multi-agent domain services, memory, embeddings, LLM provider adapters.
- `packages/core/workflow/*`: workflow validation, DAG execution, scheduler dispatch logic.
- `packages/core/jobs.py`: queue publishing and event fanout.

## Data Flow: Agent Run

```mermaid
sequenceDiagram
  participant UI as Dashboard
  participant API as API Gateway
  participant DB as PostgreSQL
  participant R as Redis
  participant W as Worker
  participant A as Agent Chain
  UI->>API: POST /api/v1/agents/runs
  API->>DB: create agent_run status=queued
  API->>DB: create job type=agent.run
  API->>R: push job id
  W->>R: pop job id
  W->>DB: mark job running
  W->>A: execute Planning -> Research -> Coding -> QA -> Memory
  A->>DB: write messages, memory, result
  A->>R: publish live events
  W->>DB: mark job completed
  R-->>UI: WebSocket event stream
```

## Data Flow: Workflow Run

```mermaid
sequenceDiagram
  participant UI as Dashboard
  participant API as API Gateway
  participant DB as PostgreSQL
  participant R as Redis
  participant W as Worker
  participant E as Workflow Engine
  UI->>API: save workflow definition
  API->>DB: validate and persist DAG
  UI->>API: execute workflow
  API->>DB: create workflow_run
  API->>R: enqueue workflow.run job
  W->>E: execute DAG in topological order
  E->>DB: write outputs and usage metrics
  E->>R: publish node/run events
```

## Persistence

PostgreSQL stores users, API keys, encrypted secrets, audit logs, agent runs, agent messages, workflows, workflow runs, jobs, usage metrics, and vector memory. The `memory_entries.embedding` column uses pgvector cosine distance for semantic search.

Redis is used for:

- Job readiness queue: `jobs:ready`.
- Pub/sub event channel: `events`.
- Rate limit counters.

## AI System

The agent chain is deterministic and runnable without external credentials. For production LLM calls, set:

```env
LLM_PROVIDER=openai-compatible
LLM_API_BASE=https://api.openai.com/v1
LLM_API_KEY=...
LLM_MODEL=...
```

The local provider remains available for offline development, CI, and environments where external network calls are not allowed.

