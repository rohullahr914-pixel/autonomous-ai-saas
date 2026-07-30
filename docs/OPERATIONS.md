# Operations Guide

## Monitoring

Prometheus scrapes:

- `api:8000/metrics`
- `agent:8001/metrics`

Grafana provisions Prometheus and Loki datasources automatically. The bundled dashboard shows API request and 5xx rates.

## Logging

Python services emit structured JSON logs to stdout through Structlog. Promtail discovers Docker containers and ships logs to Loki. Use Grafana Explore with the `service` label to filter logs.

## Health Checks

- `/health`: database and Redis connectivity.
- `/ready`: same readiness contract for load balancers.
- Docker health checks are configured for PostgreSQL and Redis.

## Background Jobs

Jobs are stored durably in PostgreSQL and pushed to Redis when ready. The worker requeues failed jobs until `max_attempts` is reached, then marks the job failed.

## Workflow Scheduler

The scheduler checks cron expressions every 30 seconds. Each due workflow creates a workflow run and a background job.

## Incident Commands

```bash
docker compose ps
docker compose logs -f --tail=200 api worker scheduler
docker compose exec db psql -U app -d ai_saas
docker compose exec redis redis-cli
```

## Release Checklist

1. Run `make lint`.
2. Run `make test`.
3. Run `make security`.
4. Build containers with `docker compose build`.
5. Run migrations.
6. Verify `/health`, `/ready`, `/metrics`, and the dashboard.

