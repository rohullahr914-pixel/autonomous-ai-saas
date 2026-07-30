# API Reference

Interactive OpenAPI documentation is served at `/docs`; the raw OpenAPI document is served at `/openapi.json`.

## Authentication

### Register

`POST /api/v1/auth/register`

Creates a user. The first registered user becomes `admin`; later self-registered users become `viewer`.

```json
{
  "email": "admin@example.com",
  "full_name": "Platform Admin",
  "password": "ChangeMe123!"
}
```

### Login

`POST /api/v1/auth/login`

Returns a bearer token and sets secure auth cookies.

```json
{
  "email": "admin@example.com",
  "password": "ChangeMe123!"
}
```

Use `Authorization: Bearer <token>` for API clients. Browser requests also send `X-CSRF-Token` for unsafe methods.

## Users

- `GET /api/v1/users`: list users. Requires `users:read`.
- `PATCH /api/v1/users/{user_id}`: update role, active state, or display name. Requires `users:write`.

## API Keys

- `GET /api/v1/api-keys`: list current user's API keys.
- `POST /api/v1/api-keys`: create an API key. The raw key is returned once.
- `DELETE /api/v1/api-keys/{api_key_id}`: revoke an API key.

API keys are accepted with `X-API-Key: <key>`.

## Secrets

- `GET /api/v1/secrets`: list secret names for current user.
- `POST /api/v1/secrets`: create or update an encrypted secret.
- `DELETE /api/v1/secrets/{secret_id}`: delete a secret.

Secret values are encrypted at rest and are not returned by the API.

## Memory

- `POST /api/v1/memory`: store long-term memory.
- `POST /api/v1/memory/search`: semantic search over the current user and global memory.

```json
{
  "namespace": "agent",
  "query": "deployment risk",
  "limit": 5
}
```

## Agents

- `POST /api/v1/agents/runs`: start a multi-agent run.
- `GET /api/v1/agents/runs`: list current user's runs.
- `GET /api/v1/agents/runs/{run_id}`: inspect run status and result.
- `GET /api/v1/agents/runs/{run_id}/messages`: inspect agent-to-agent messages.

```json
{
  "prompt": "Plan a secure rollout for the billing workflow.",
  "async_execution": true
}
```

## Workflows

- `GET /api/v1/workflows/node-types`: supported trigger/action node types.
- `GET /api/v1/workflows`: list workflows.
- `POST /api/v1/workflows`: create workflow.
- `GET /api/v1/workflows/{workflow_id}`: retrieve workflow.
- `PATCH /api/v1/workflows/{workflow_id}`: update workflow.
- `POST /api/v1/workflows/{workflow_id}/execute`: enqueue or run workflow.
- `GET /api/v1/workflows/{workflow_id}/runs`: list workflow runs.

Workflow definitions are DAGs:

```json
{
  "nodes": [
    {"id": "manual-1", "type": "trigger.manual", "config": {}, "position": {"x": 64, "y": 90}},
    {"id": "ai-1", "type": "action.ai_task", "config": {"prompt": "Process {{ input }}"}}
  ],
  "edges": [
    {"source": "manual-1", "target": "ai-1"}
  ]
}
```

## Jobs, Analytics, Audit

- `GET /api/v1/jobs`: list jobs.
- `GET /api/v1/jobs/{job_id}`: inspect a job.
- `GET /api/v1/analytics/summary`: aggregate platform metrics.
- `GET /api/v1/audit`: latest audit records.

## System

- `GET /health`: health checks for API, database, Redis.
- `GET /ready`: readiness checks.
- `GET /metrics`: Prometheus metrics.
- `WS /ws/events`: authenticated WebSocket event stream.

