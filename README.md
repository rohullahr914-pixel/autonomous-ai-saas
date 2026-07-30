# Autonomous AI SaaS

Production-grade Python SaaS platform with FastAPI, PostgreSQL + pgvector, Redis, JWT auth, RBAC, multi-agent AI orchestration, RAG memory, workflow automation, WebSockets, monitoring, centralized logging, and Docker-based deployment.

## One-Command Start

```bash
cp .env.example .env
docker compose up --build -d
```

Open:

- Dashboard: http://localhost
- API docs: http://localhost/docs
- Grafana: http://localhost:3000
- Prometheus: http://localhost:9090

Default bootstrap account:

- Email: `admin@example.com`
- Password: `ChangeMe123!`

Change `SECRET_KEY`, `DEFAULT_ADMIN_PASSWORD`, and database credentials before running with `ENVIRONMENT=production`.

## Local Development

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env
docker compose up -d db redis
alembic upgrade head
python scripts/create_admin.py
uvicorn apps.api.main:app --reload
```

Windows PowerShell:

```powershell
.\scripts\install.ps1
docker compose up -d db redis
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe scripts\create_admin.py
.\.venv\Scripts\uvicorn.exe apps.api.main:app --reload
```

## Services

- `api`: FastAPI gateway, dashboard, OpenAPI, auth, RBAC, REST APIs, WebSockets, metrics.
- `agent`: Dedicated internal FastAPI service for multi-agent execution.
- `worker`: Redis-backed background job consumer for agent runs and workflow runs.
- `scheduler`: Cron dispatcher for scheduled workflows and due jobs.
- `db`: PostgreSQL with pgvector for relational data and semantic memory.
- `redis`: Cache, event bus, and queue transport.
- `nginx`: Reverse proxy with HTTP and HTTPS listeners.
- `prometheus`, `grafana`, `loki`, `promtail`: Metrics, dashboards, and centralized logs.

## Core Features

- JWT authentication with secure cookies and bearer token support.
- RBAC roles: `admin`, `operator`, `viewer`.
- API key management with hashed keys and scoped records.
- CSRF protection for cookie-authenticated unsafe requests.
- Redis-backed rate limiting.
- Audit logs for security-sensitive changes.
- Encrypted user secrets with Fernet.
- Multi-agent chain: Planning, Research, Coding, QA, Memory.
- Long-term memory in pgvector and deterministic local embeddings.
- RAG retrieval inside agent and workflow execution.
- Drag-and-drop dashboard workflow builder.
- Trigger/action workflow engine with manual, schedule, transform, HTTP, AI, memory, and notification nodes.
- Background jobs and scheduler.
- Prometheus metrics, Grafana dashboards, JSON logs, Loki ingestion.

## Common Commands

```bash
make install
make lint
make test
make security
make migrate
make deploy
make logs
make down
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [Deployment Guide](docs/DEPLOYMENT.md)
- [Security Model](docs/SECURITY.md)
- [Operations Guide](docs/OPERATIONS.md)

