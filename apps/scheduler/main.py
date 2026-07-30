from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select

from packages.core.db import AsyncSessionLocal
from packages.core.jobs import publish_job
from packages.core.models import Job, JobStatus
from packages.core.observability.logging import configure_logging
from packages.core.redis import close_redis
from packages.core.workflow.scheduler import dispatch_due_workflows

configure_logging()
logger = structlog.get_logger(__name__)


async def scheduler_tick() -> None:
    async with AsyncSessionLocal() as session:
        dispatched = await dispatch_due_workflows(session)
        due_jobs = (
            await session.execute(
                select(Job).where(Job.status == JobStatus.QUEUED, Job.run_at <= datetime.now(timezone.utc)).limit(200)
            )
        ).scalars()
        due_count = 0
        for job in due_jobs:
            await publish_job(job.id)
            due_count += 1
        await session.commit()
    logger.info("scheduler_tick", workflows_dispatched=dispatched, due_jobs_published=due_count)


async def main_async() -> None:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(scheduler_tick, "interval", seconds=30, max_instances=1, coalesce=True)
    scheduler.start()
    logger.info("scheduler_started")
    try:
        await scheduler_tick()
        while True:
            await asyncio.sleep(3600)
    finally:
        scheduler.shutdown(wait=False)
        await close_redis()


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()

