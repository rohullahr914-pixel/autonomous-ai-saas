from __future__ import annotations

import uuid
import json
from datetime import datetime, timezone
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.core.models import Job, JobStatus
from packages.core.redis import get_redis

logger = structlog.get_logger(__name__)
READY_QUEUE = "jobs:ready"
EVENT_CHANNEL = "events"


async def publish_job(job_id: uuid.UUID) -> None:
    try:
        await get_redis().rpush(READY_QUEUE, str(job_id))
    except Exception as exc:  # pragma: no cover - exercised when Redis is down
        logger.warning("job_publish_failed", job_id=str(job_id), error=str(exc))


async def enqueue_job(
    session: AsyncSession,
    *,
    job_type: str,
    payload: dict[str, Any],
    run_at: datetime | None = None,
    max_attempts: int = 3,
) -> Job:
    job = Job(type=job_type, payload=payload, run_at=run_at or datetime.now(timezone.utc), max_attempts=max_attempts)
    session.add(job)
    await session.flush()
    if job.run_at <= datetime.now(timezone.utc):
        await publish_job(job.id)
    return job


async def next_job_id(timeout: int = 5) -> uuid.UUID | None:
    result = await get_redis().blpop(READY_QUEUE, timeout=timeout)
    if not result:
        return None
    _, raw_id = result
    return uuid.UUID(raw_id)


async def get_queued_job(session: AsyncSession, job_id: uuid.UUID) -> Job | None:
    result = await session.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if job is None or job.status != JobStatus.QUEUED:
        return None
    return job


async def publish_event(event: str, payload: dict[str, Any]) -> None:
    try:
        await get_redis().publish(EVENT_CHANNEL, json.dumps({"event": event, "payload": payload}, default=str))
    except Exception as exc:  # pragma: no cover
        logger.warning("event_publish_failed", event=event, error=str(exc))
