from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

import structlog

from packages.core.agents.orchestrator import MultiAgentOrchestrator
from packages.core.db import AsyncSessionLocal
from packages.core.jobs import get_queued_job, next_job_id, publish_job
from packages.core.models import Job, JobStatus
from packages.core.observability.logging import configure_logging
from packages.core.redis import close_redis
from packages.core.workflow.engine import WorkflowEngine

configure_logging()
logger = structlog.get_logger(__name__)


async def process_job(job_id: uuid.UUID) -> None:
    async with AsyncSessionLocal() as session:
        job = await get_queued_job(session, job_id)
        if job is None:
            return
        job.status = JobStatus.RUNNING
        job.attempts += 1
        await session.commit()
        try:
            result = await _dispatch(job)
            job.status = JobStatus.COMPLETED
            job.result = result
            job.error = None
            await session.commit()
            logger.info("job_completed", job_id=str(job.id), job_type=job.type)
        except Exception as exc:
            await session.rollback()
            fresh = await session.get(Job, job_id)
            if fresh is None:
                return
            fresh.error = str(exc)
            if fresh.attempts < fresh.max_attempts:
                fresh.status = JobStatus.QUEUED
                fresh.run_at = datetime.now(timezone.utc)
                await session.commit()
                await publish_job(fresh.id)
                logger.warning("job_requeued", job_id=str(fresh.id), error=str(exc))
            else:
                fresh.status = JobStatus.FAILED
                await session.commit()
                logger.exception("job_failed", job_id=str(fresh.id), error=str(exc))


async def _dispatch(job: Job) -> dict:
    async with AsyncSessionLocal() as session:
        if job.type == "agent.run":
            run = await MultiAgentOrchestrator(session).run_existing(uuid.UUID(job.payload["run_id"]))
            await session.commit()
            return {"agent_run_id": str(run.id), "status": run.status.value}
        if job.type == "workflow.run":
            run = await WorkflowEngine(session).execute_run(uuid.UUID(job.payload["run_id"]))
            await session.commit()
            return {"workflow_run_id": str(run.id), "status": run.status.value}
    raise ValueError(f"Unsupported job type: {job.type}")


async def worker_loop() -> None:
    logger.info("worker_started")
    try:
        while True:
            job_id = await next_job_id(timeout=5)
            if job_id is None:
                continue
            await process_job(job_id)
    finally:
        await close_redis()


def main() -> None:
    asyncio.run(worker_loop())


if __name__ == "__main__":
    main()

